"""The close ledger. Decisions, source corrections and issue writes share a workspace lock."""
from datetime import timedelta
from hashlib import sha256
import json

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from evidence.ingest import money, display
from pilot import store
from pilot.views import _context, _issue, _read
from . import briefs, cases, close_book as book, governance, month_brief, month_context, month_story, ops
from .models import BriefIssue, CloseEvent, CostReview, ReviewCase


PURPOSE = "month-end-v1"
QUESTION = "Do the supplier invoice and complete cost records support this month’s figures?"
LABELS = {"closed": "Closed", "returned": "Returned to review", "reopened": "Reopened",
          "target": "Direct AI target set"}


def stale(row, prior, related, plan):
    last = row.issue
    if not last:
        return ""
    if row.pk != last.review:
        return "Source revised"
    if (prior.pk if prior else None) != last.basis:
        if prior and last.inputs["prior"] and prior.summary["digest"] == last.inputs["prior"]["digest"]:
            row.reason_detail = (f"{prior.month:%B}’s invoice changed after issue {last.number}. "
                                 f"{row.month:%B}’s recorded charges are unchanged.")
        return "Comparison revised"
    if cases.note_for(related)[0] != last.inputs["cases"]:
        return "Findings changed"
    if row.target != last.inputs.get("target"):
        return "Target revised"
    return "Separate plan changed" if last.inputs["plan"] != plan else ""


def next_action(row, owner):
    if row.closed:
        return "Closed", "View close record", row.url
    if not row.summary["comparable"]:
        return "Scope held", "Check the export", row.source_url
    if row.gap is None:
        return "Invoice missing", "Add invoice" if owner else "Check charges", (
            row.source_url + "&invoice=1#check-invoice" if owner else row.source_url)
    if row.gap != "0":
        return "Invoice gap", "Trace the difference", row.source_url
    if row.prior and row.prior.gap != "0":
        return "Prior invoice open", f"Check {row.prior.month:%B}", row.prior.url
    if row.wait_for_prior:
        return "Comparison on hold", f"Finish {row.prior.month:%B}", row.prior.url
    if row.open_items:
        return "Review open", "Review case", f"/cases/{row.open_items[0].pk}/"
    if not row.verified:
        return "Review needed", "Request a check" if owner else "Check status", row.url
    return "Ready to close", "Finish close" if owner else "View status", row.url


def board(seat):
    scope = {"watch_id": seat.workspace_id}
    def newest(model, field):
        objects = model.objects.filter(**scope)
        if model == CloseEvent:
            objects = objects.exclude(kind="target")
        return {(r.provider, r.month): r for r in objects.order_by("provider", "month", "-pk")
                .distinct("provider", "month").defer(field)}
    rows = newest(CostReview, "pages")
    editions = newest(BriefIssue, "document")
    decisions = newest(CloseEvent, "detail")
    limits = {(e.provider, e.month): e.detail["amount"] for e in CloseEvent.objects.filter(
        **scope, kind="target").order_by("provider", "month", "-pk").distinct("provider", "month")}
    members = cases._members(seat)
    peers = {s.pk: s for s in members.values() if s.role == "reviewer"}
    today = timezone.now().date()
    questions = [cases._decorate(c, members, seat, today) for c in ReviewCase.objects.filter(**scope)
                 .prefetch_related("events", "responses").order_by("due", "pk")]
    owner = seat.role == "owner"
    outlook = month_context.outlook(seat, owner)
    plan = month_context.note(outlook)
    for key, row in rows.items():
        row.gap = briefs.snapshot(row)["gap"]
        row.url = f"/desk/{row.pk}/"
        row.source_url = f"/budget/full/?review={row.pk}"
    for (provider, month), row in rows.items():
        key = provider, month
        prior = rows.get((provider, (month - timedelta(days=1)).replace(day=1)))
        row.candidate = prior
        row.prior = prior if cases.compatible(row, prior) else None
        row.related = cases.related(questions, row, row.prior)
        row.open_items = [c for c in row.related if not c.closed]
        row.check = next((c for c in row.related if c.topic == "close"), None)
        result = row.check.result if row.check else None
        row.verified = bool(result and result.finding == "verified" and result.actor in peers and
                            result.basis == cases._snapshot(row, row.prior, "close"))
        row.issue = editions.get(key)
        row.target = limits.get(key)
        row.variance = book.variance(row, row.target)
        row.reason = stale(row, row.prior, row.related, plan)
        row.last = decisions.get(key)
        row.closed = bool(row.last and row.last.kind == "closed" and row.issue and
                          row.last.issue == row.issue.pk and row.last.review == row.pk and
                          row.reason in ("", "Separate plan changed"))
    for row in rows.values():
        # A previously signed-off comparison must be closed again after its
        # source changed. Never invalidate an unrelated next-month peer finding.
        row.wait_for_prior = bool(row.prior and row.prior.last and not row.prior.closed)
        row.ready = bool(row.summary["comparable"] and not row.wait_for_prior and not row.closed
                         and row.gap == "0" and (not row.prior or row.prior.gap == "0")
                         and not row.open_items and row.verified)
        row.state, row.step, row.action_url = next_action(row, owner)
    ordered = sorted(rows.values(), key=lambda r: (bool(r.reason), not r.closed, r.month, r.pk), reverse=True)
    highlight = next((r for r in ordered if r.reason == "Source revised" and r.last and not r.closed), None)
    if highlight:
        before = highlight.issue.inputs["source"]
        after = briefs.snapshot(highlight)
        highlight.change = ""
        if before["ai"] is not None and after["ai"] is not None and before["ai"] != after["ai"]:
            delta = money(after["ai"], aggregate=True) - money(before["ai"], aggregate=True)
            direction = "rose" if delta > 0 else "fell"
            highlight.change = f"Direct AI {direction} by {month_story.usd(display(abs(delta)))}."
            if before["total"] == after["total"]:
                highlight.change += f" Recorded charges stayed at {month_story.usd(after['total'])}."
        elif (before["digest"] == after["digest"] and before["before"] == after["before"]
              and before["tax"] is not None and after["tax"] is not None and before["tax"] != after["tax"]):
            delta = money(after["tax"]) - money(before["tax"])
            direction = "rose" if delta > 0 else "fell"
            highlight.change = (f"Invoice tax {direction} by {month_story.usd(display(abs(delta)))}. "
                                "Pretax charges were unchanged.")
        highlight.dependents = [r for r in ordered if r.prior is highlight and r.reason]
    active = [c for c in questions if not c.closed]
    mine = [c for c in active if c.can_respond or owner and (c.needs_owner or c.mine)]
    latest = {r.provider: r for r in sorted(rows.values(), key=lambda r: r.month)}
    return dict(_context(seat, []), months=ordered, year_ends=list(latest.values()), highlight=highlight, can_export=governance.may_export(seat),
                attention=sum(bool(r.reason) for r in ordered), unresolved=len(active),
                mine=mine, late=sum(c.overdue for c in active), today=today, suggested=today + timedelta(days=3),
                peers=peers, people=[(pk, cases._name(peers, pk)) for pk in peers], outlook=outlook,
                closed=sum(r.closed for r in ordered), ready=sum(r.ready for r in ordered),
                gaps=sum(r.gap not in (None, "0") for r in ordered),
                missing=sum(r.gap is None for r in ordered))


def binding(seat, ctx):
    row = ctx["row"]
    state = [seat.pk, seat.role, row.pk, row.prior.pk if row.prior else 0,
             row.prior.last.pk if row.prior and row.prior.last else 0,
             ctx["events"][0].pk if ctx["events"] else 0, ctx["stamp"],
             [cases._binding(seat, c) for c in row.related], list(ctx["peers"])]
    return sha256(json.dumps(state).encode()).hexdigest()


def request_check(seat, row, ctx, post):
    pending = row.check and not row.check.closed and row.check.respond and not row.check.result
    if not row.summary["comparable"] or row.gap != "0" or row.verified or pending:
        raise store.Conflict
    case = row.check or ReviewCase(watch_id=seat.workspace_id, provider=row.provider, month=row.month,
                                  question=QUESTION, topic="close")
    if row.check:
        case.turn += 1
    case.source, case.basis = row, cases._snapshot(row, row.prior, "close")
    case.status = "assigned"
    note = cases._assignment(case, {"assignee": post.get("assignee"), "due": post.get("due"),
                                    "respond": "yes"}, ctx["peers"], ctx["today"])
    cases._event(seat, case, "assign" if row.check else "create", note)


def change(request, seat, ctx, inputs, document):
    row, post = ctx["row"], request.POST
    if seat.role != "owner":
        raise PermissionDenied
    if (ops.paused() or any(len(v) != 1 for _, v in post.lists()) or
            _read(request, seat, PURPOSE)[1] != binding(seat, ctx)):
        raise store.Conflict
    action = post.get("action")
    if row.closed:
        if action != "reopen":
            raise store.Conflict
        book.record(seat, row, "reopened", row.issue.pk, reason=cases._text(post, "note", 300),
                    decision=row.last.pk)
    elif action == "target" and ctx["can_target"]:
        limit = display(money(post.get("amount", "").strip()))
        if limit == row.target:
            raise store.Conflict
        book.record(seat, row, "target", amount=limit, previous=row.target)
    elif action == "request":
        request_check(seat, row, ctx, post)
    elif action == "close" and row.ready and post.get("confirm") == "yes":
        if ctx["issue_ready"]:
            briefs.submit(seat, ctx, "issue", inputs, document, ctx["stamp"])
        item = briefs.series(seat, row).first()
        if not item or item.inputs.get("target") != row.target:
            raise store.Conflict
        response = row.check.result
        book.record(seat, row, "closed", item.pk, identifier=item.identifier,
                    document_sha256=briefs.checksum(item.document), source=inputs["source"],
                    prior=inputs["prior"], prior_decision=row.prior.last.pk if row.prior and row.prior.closed else None,
                    target=row.target, case=row.check.pk,
                    response=response.pk, reviewer=response.actor, turn=row.check.turn)
    else:
        raise store.Conflict
    return redirect(row.url)


def receipt(seat, row, ctx, key):
    if not ctx["can_export"]:
        raise PermissionDenied
    entry = next((e for e in ctx["events"] if str(e.pk) == key and e.kind == "closed"), None)
    if not entry:
        raise Http404
    item = briefs.series(seat, row).get(pk=entry.issue)
    if briefs.checksum(item.document) != entry.detail["document_sha256"]:
        raise store.Conflict
    ops.audit(seat, "close.export")
    return JsonResponse(dict(schema="yawn.close.v1", decision=entry.pk, closed=entry.created.isoformat(),
                        owner_seat=entry.actor, workspace=seat.workspace_id, provider=row.provider,
                        month=row.month.isoformat()[:7], currency="USD", record=entry.detail,
                        current_at_download=row.closed and entry.pk == row.last.pk,
                        scope="Historical review. Verify current status before use. No payment authorization."),
                        headers={"Content-Disposition": f'attachment; filename="{item.identifier}-close-{entry.pk}.json"'})


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def period(request, pk):
    seat = briefs.access(request)
    ctx = board(seat)
    row = next((r for r in ctx["months"] if r.pk == pk), None)
    if not row:
        if request.method == "GET" and 0 < pk < 2**63:
            old = cases._reviews(seat).filter(pk=pk).first()
            if old:
                current = next(r for r in ctx["months"] if r.month == old.month and r.provider == old.provider)
                return redirect(current.url)
        raise Http404
    story = month_story.findings(row.summary, row.invoice, row.prior)
    month_brief.illustrate(story, row.summary, row.prior)
    ctx.update(ctx["outlook"])
    ctx.update(row=row, selected=row, story=story, events=list(book.events(seat, row)),
               pace=book.pace(row, row.prior), can_target=row.summary["comparable"] and
               bool(month_story.select(row.summary, "ai")))
    for e in ctx["events"]:
        e.title = LABELS[e.kind]
    inputs, document, stamp = briefs.build(seat, row, row.candidate, ctx, cases._reviews(seat))
    ctx.update(stamp=stamp, preview=document.split("\n\n", 1)[0].partition("\n")[2])
    try:
        if request.method == "POST":
            return change(request, seat, ctx, inputs, document)
        if "receipt" in request.GET:
            return receipt(seat, row, ctx, request.GET["receipt"])
    except (store.Conflict, ValueError) as exc:
        transaction.set_rollback(True)
        ctx["error"] = str(exc) if isinstance(exc, ValueError) else "This decision is no longer available. Refresh the close."
        return render(request, "close_changed.html", ctx, status=422 if isinstance(exc, ValueError) else 409)
    ctx["token"] = _issue(request, seat, PURPOSE, binding(seat, ctx))
    return render(request, "period_close.html", ctx)
