"""Immutable local editions. All writers serialize on the workspace lock."""
from datetime import timedelta
from hashlib import sha256
import secrets

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET
from django.core.exceptions import PermissionDenied

from evidence.ingest import display, money
from pilot import store
from pilot.views import _context
from . import cases, full_history, governance, month_context, month_story, ops
from .models import BriefIssue, CostReview, ReviewCase, Workspace


def scripted(request, template, context):
    context["nonce"] = secrets.token_urlsafe(24)
    response = render(request, template, context)
    response.progress_nonce = context["nonce"]
    return response


def checksum(text):
    return sha256(text.encode()).hexdigest()


def series(seat, row):
    return BriefIssue.objects.filter(watch_id=seat.workspace_id, provider=row.provider,
                                     month=row.month).defer("document").order_by("-number")


def snapshot(row):
    if not row:
        return None
    r = row.summary
    doc = row.invoice
    return dict(id=row.pk, revision=row.revision, saved=row.saved.isoformat(), month=r["start"],
                digest=r["digest"], total=r["total"], ai=r["ai"] if month_story.select(r, "ai") else None,
                invoice=doc["digest"] if doc else None, before=doc["before"] if doc else None,
                tax=doc["tax"] if doc else None, payable=doc["total"] if doc else None,
                gap=full_history.compare_invoice(r, doc) if doc else None)


def label(s):
    return f"{s['month'][:7]} · review {s['id']} v{s['revision']}" if s else "No comparison month"


def change_lines(before, after):
    if before == after:
        return []
    lines = [f"{label(before)} → {label(after)}"]
    if not before or not after:
        return lines
    for k, name in (("total", "Recorded charges"), ("ai", "Direct AI"), ("before", "Invoice before tax"),
                    ("tax", "Tax"), ("payable", "Invoice including tax"), ("gap", "Pretax difference")):
        if before[k] != after[k]:
            lines.append(f"{name} · {before[k] or 'Unavailable'} → {after[k] or 'Unavailable'} USD")
    if before["digest"] == after["digest"]:
        lines.append("Recorded charges unchanged. Invoice evidence changed.")
    elif before["total"] == after["total"]:
        lines.append("Same recorded total. Source records changed.")
    delta = invoice_delta(before, after)
    if delta:
        if delta["reduction"] != "0":
            direction = "narrowed" if delta["smaller"] else "grew"
            lines.append(f"Absolute pretax difference {direction} by {month_story.usd(delta['reduction'])}.")
        if delta["gross"] != "0":
            lines.append(f"Invoice change including tax · {month_story.usd(delta['gross'])}. No savings inferred.")
    if before["gap"] not in (None, "0") and after["gap"] == "0":
        lines.append("Difference cleared arithmetically. Confirm scope and completeness separately.")
    return lines


def invoice_delta(before, after):
    if not (before and after and before["invoice"] and after["invoice"]):
        return None
    def scaled(s, key):
        return money(s[key].lstrip("-"), aggregate=True)
    reduction = abs(scaled(before, "gap")) - abs(scaled(after, "gap"))
    return dict(old=before, new=after, smaller=reduction >= 0, reduction=display(abs(reduction)),
                gross=display(scaled(after, "payable") - scaled(before, "payable")))


def changes(inputs, last):
    if not last:
        return []
    previous = last.inputs
    lines = change_lines(previous["source"], inputs["source"])
    if previous["source"] == inputs["source"] and previous["prior"] != inputs["prior"]:
        lines.append("This month’s recorded amounts and evidence are unchanged.")
    lines += change_lines(previous["prior"], inputs["prior"])
    if inputs["cases"] != previous["cases"]:
        lines.append("Investigation status or reviewer findings changed.")
    if inputs["plan"] != previous["plan"]:
        lines.append("The separate planning appendix changed.")
    if previous["calculation"] != inputs["calculation"] and not lines:
        lines.append("The review calculation or presentation changed. Compare the previous brief.")
    return lines


def build(seat, row, prior, ctx, reviews):
    """Assemble the preview and the exact material a signed submission can issue."""
    ctx["scope_held"] = bool(prior and not cases.compatible(row, prior))
    if ctx["scope_held"]:
        prior = None
    ctx.update(cases.context(seat, row, prior))
    last = series(seat, row).first()
    note = month_context.note(ctx)
    source, basis = snapshot(row), snapshot(prior)
    story = ctx["story"]
    detail = full_history.brief(row, story["movement"], story, prior, ctx["business"], note)
    inputs = dict(source=source, prior=basis, cases=ctx["case_note"], plan=note,
                  calculation=checksum(detail), action=story["action"])
    previous = last.inputs["source"] if last else snapshot(
        reviews.filter(provider=row.provider, month=row.month, pk__lt=row.pk).defer("pages").order_by("-pk").first())
    earlier = last.inputs["prior"] if last else snapshot(
        reviews.filter(pk=row.summary.get("comparison")).defer("pages").first())
    if ctx["scope_held"]:
        earlier = None
    delta = changes(inputs, last)
    if not last:
        if previous:
            delta = change_lines(previous, source)
        if row.summary.get("comparison") != (prior.pk if prior else None):
            delta += change_lines(earlier, basis)
    ctx.update(last_issue=last, issue_changes=delta, issue_ready=not last or bool(delta),
               basis_changed=earlier != basis, source_changed=bool(previous and previous != source),
               earlier=earlier, new_basis=basis, same_charges=previous and previous["digest"] == source["digest"],
               correction=invoice_delta(previous, source) if previous != source else None,
               basis_correction=invoice_delta(earlier, basis) if earlier != basis else None,
               editions=series(seat, row).only("number", "issued", "review", "basis", "watch_id", "provider", "month"),
               affected=following(seat, row))
    lines = ["Decision summary", f"Recorded charges · {month_story.usd(source['total'])}"]
    if source["ai"] is not None:
        lines.append(f"Direct AI · {month_story.usd(source['ai'])}")
    if ctx["scope_held"]:
        lines.append("Comparison held · The prior month has a different or unverified billing identity.")
    if "change" in story["lookup"]:
        lines.append("Direct AI change · " + story["lookup"]["change"]["value"])
    for s, title in ((source, "Current"), (basis, "Prior")):
        if s:
            check = "No invoice checked" if s["gap"] is None else (
                "Agrees before tax" if s["gap"] == "0" else "Open difference · " + month_story.usd(s["gap"]))
            lines.append(f"{title} · {label(s)} · {check}")
    action = story["action"]
    if ctx["case_count"]:
        action = "Review the open investigation record and confirm which findings still apply."
    elif basis and basis["gap"] not in (None, "0") and source["gap"] in (None, "0"):
        action = "Check the prior invoice difference separately before sharing the comparison."
    lines += ["Next step · " + action, "", "Revision history",
              *(delta or ["First issue basis." if not last else "No changes since the latest issue."]),
              "", "Investigations and independent findings", ctx["case_note"] or "No linked investigation.",
              "Verification does not authorize payment.", "", "Financial findings and scope", detail.rstrip()]
    if prior:
        lines += [f"Prior saved {basis['saved']} · {prior.summary['version']}"]
        if basis["invoice"]:
            lines += [f"Prior invoice · {prior.summary['ref']} · pretax {basis['before']} · tax {basis['tax']} · "
                      f"total {basis['payable']} USD", "Prior invoice SHA-256 " + basis["invoice"]]
    lines += ["", "Local snapshot · Check issue history for superseding copies before relying on this report."]
    document = "\n".join(lines) + "\n"
    stamp = checksum(f"{last.pk if last else 0}\n{document}")
    return inputs, document, stamp


def following(seat, row):
    """Direct link from a correction to a previously issued comparison that now needs attention."""
    month = (row.month.replace(day=28) + timedelta(days=4)).replace(day=1)
    item = BriefIssue.objects.filter(watch_id=seat.workspace_id, provider=row.provider, month=month
                                    ).only("basis", "month", "number").order_by("-number").first()
    if item and item.basis != row.pk:
        later = CostReview.objects.filter(watch_id=seat.workspace_id, provider=row.provider,
                                          month=month).defer("pages").order_by("-pk").first()
        if later and cases.compatible(later, row):
            item.current = later.pk
            return item


def download(document, name):
    return HttpResponse(document, content_type="text/plain; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}.txt"'})


def submit(seat, ctx, action, inputs, document, stamp):
    row, prior, last = ctx["selected"], inputs["prior"], ctx["last_issue"]
    if action == "export":
        ops.audit(seat, "cost.export")
        filename = f"draft-{row.month:%Y%m}-r{row.pk}-b{prior['id'] if prior else 0}-{stamp[:12]}"
        return download(f"DRAFT · {filename} · Unissued working copy\n\n" + document, filename)
    if seat.role != "owner":
        raise PermissionDenied
    if ops.paused() or not ctx["issue_ready"]:
        raise store.Conflict
    item = BriefIssue(watch_id=seat.workspace_id, provider=row.provider, month=row.month,
                      number=last.number + 1 if last else 1, issued=timezone.now(), issuer=seat.pk,
                      review=row.pk, basis=prior["id"] if prior else None, previous=last.pk if last else None,
                      inputs=inputs)
    prefix = [f"{item.identifier} · Issue {item.number} · {row.month:%B %Y} · {row.provider}",
              f"Issued {item.issued.isoformat()} · Owner seat {seat.pk} · Local copy",
              f"Supersedes {last.identifier}" if last else "First issue"]
    item.document = "\n".join(prefix) + "\n\n" + document
    item.save(force_insert=True)
    ops.audit(seat, "cost.issued")
    return redirect(item.url)


def access(request):
    seat = store.member(request.user, request.session)
    Workspace.objects.select_for_update().get(pk=seat.workspace_id)
    seat = store.member(request.user, request.session)
    seat.workspace = store._workspace(seat)
    return seat


@login_required
@require_GET
@transaction.atomic
def archive(request, pk):
    seat = access(request)
    item = get_object_or_404(BriefIssue, pk=pk, watch_id=seat.workspace_id)
    if not governance.may_export(seat):
        raise PermissionDenied
    if "download" in request.GET:
        ops.audit(seat, "cost.export")
        return download(item.document, item.identifier)
    last = series(seat, item).first()
    previous = series(seat, item).filter(pk=item.previous).first()
    accepted = CostReview.objects.only("summary").get(watch_id=seat.workspace_id, pk=item.review)
    row = CostReview.objects.filter(watch_id=seat.workspace_id, provider=item.provider,
                                    month=item.month).defer("pages").order_by("-pk").first()
    prior_month = (row.month - timedelta(days=1)).replace(day=1)
    prior = CostReview.objects.filter(watch_id=seat.workspace_id, provider=item.provider,
                                      month=prior_month).defer("pages").order_by("-pk").first()
    if prior and not cases.compatible(row, prior):
        prior = None
    plan = month_context.note(month_context.outlook(seat, seat.role == "owner"))
    changed = (row.pk != item.review or (prior.pk if prior else None) != item.basis or
               cases.context(seat, row, prior)["case_note"] != item.inputs["cases"])
    return scripted(request, "issued.html", dict(_context(seat, []), item=item, latest=last, current=row,
                  pinned_basis=item.basis or (None if accepted.summary.get("comparison") else 0),
                  changed=changed, plan_changed=item.inputs["plan"] != plan, previous=previous, digest=checksum(item.document),
                  body=item.document.partition("\n\n")[2].split("\n\n")))


@login_required
@require_GET
@transaction.atomic
def desk(request):
    seat = access(request)
    scope = {"watch_id": seat.workspace_id}
    rows = CostReview.objects.filter(**scope).order_by("provider", "month", "-pk").distinct(
        "provider", "month").defer("pages")
    current = {(r.provider, r.month): r for r in rows}
    issues = BriefIssue.objects.filter(**scope).order_by("provider", "month", "-number").distinct(
        "provider", "month").defer("document")
    editions = {(i.provider, i.month): i for i in issues}
    questions = list(ReviewCase.objects.filter(**scope).prefetch_related("responses").order_by("pk"))
    plan = month_context.note(month_context.outlook(seat, seat.role == "owner")) if editions else ""
    for (provider, month), row in current.items():
        prior_month = (month - timedelta(days=1)).replace(day=1)
        prior = current.get((provider, prior_month))
        last = editions.get((provider, month))
        row.issue = last
        row.gap = snapshot(row)["gap"]
        row.reason = ""
        if last:
            if prior and not cases.compatible(row, prior):
                prior = None
            related = cases.related(questions, row, prior)
            if row.pk != last.review:
                row.reason = "Source revised"
            elif (prior.pk if prior else None) != last.basis:
                row.reason = "Comparison revised"
                if prior and last.inputs["prior"] and prior.summary["digest"] == last.inputs["prior"]["digest"]:
                    row.reason_detail = (f"{prior.month:%B}’s invoice changed after issue {last.number}. "
                                         f"{row.month:%B}’s recorded charges are unchanged.")
            elif cases.note_for(related)[0] != last.inputs["cases"]:
                row.reason = "Findings changed"
            elif last.inputs["plan"] != plan:
                row.reason = "Separate plan changed"
    ordered = sorted(current.values(), key=lambda r: (bool(r.reason), r.month, r.pk), reverse=True)
    return scripted(request, "desk.html", dict(_context(seat, []), months=ordered,
                  attention=sum(bool(r.reason) for r in ordered), can_export=governance.may_export(seat),
                  unresolved=sum(c.status != "resolved" for c in questions)))
