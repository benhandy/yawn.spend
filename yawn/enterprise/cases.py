"""Monthly investigations. A reviewer response is an append, never a bill edit."""
from datetime import date, timedelta
from hashlib import sha256
import json

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import render, redirect
from django.urls import path
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from pilot import store
from pilot.urls import asset
from pilot.views import _context, _issue, _read
from . import close_book, full_history, month_story, ops
from .models import BriefIssue, CaseEvent, CaseResponse, CostReview, Membership, ReviewCase, Workspace

PURPOSE = "monthly-investigation-v1"
FINDINGS = {
    "verified": "Figures verified", "evidence": "Additional evidence required",
    "disputed": "Amount disputed", "explained": "Explanation received",
    "scope": "Scope mismatch", "unknown": "Unable to verify",
}
STATES = {
    "assigned": "Assigned", "active": "Under investigation", "waiting": "Awaiting evidence",
    "disputed": "Disputed", "resolved": "Resolved", "reopened": "Reopened",
}
TOPICS = {
    "close": "Month-end evidence", "invoice": "Invoice check", "change": "Direct AI change",
    "ai": "Direct AI charges", "total": "Reported charges",
}

def _reviews(seat):
    return CostReview.objects.filter(watch_id=seat.workspace_id).defer("pages")


def _prior(seat, row):
    month = (row.month - timedelta(days=1)).replace(day=1)
    return _reviews(seat).filter(month=month, provider=row.provider).order_by("-pk").first()


def _ai_rows(row):
    """Ignore invoice-only revisions and unrelated services. Keep offsetting row changes."""
    if not hasattr(row, "_ai_key"):
        groups = row.summary["groups"]
        hashes = []
        for block in row.pages:
            for _, index, *fields in full_history.page_rows(block):
                g = groups[index]
                if g["category"] == "ai":
                    raw = json.dumps([full_history.group_key(g), fields], sort_keys=True)
                    hashes.append(sha256(raw.encode()).digest())
        row._ai_key = sha256(b"".join(sorted(hashes))).hexdigest()
    return row._ai_key


def _choices(row, prior):
    """Only offer findings for which the review actually has evidence."""
    facts = month_story.findings(row.summary, row.invoice, prior)["lookup"]
    keys = {"invoice": "invoice" if row.invoice else "unchecked", "change": "change",
            "ai": "ai", "total": "total" if "total" in facts else "limits"}
    return [(topic, f"{TOPICS[topic]} · {facts[key]['value']}") for topic, key in keys.items()
            if key in facts]


def _snapshot(row, prior, topic):
    r = row.summary
    fact = month_story.findings(r, row.invoice, prior)["lookup"]
    if topic == "close":
        return dict(review=row.pk, revision=row.revision, month=str(row.month), provider=row.provider,
                    prior=None, prior_revision=None, title=TOPICS[topic], amount=month_story.usd(r["total"]),
                    reason="Check scope, account, original rows and the pretax invoice. Totals alone cannot confirm coverage.",
                    ref="invoice" if row.invoice else "", invoice=row.invoice["digest"] if row.invoice else "",
                    usage=r["digest"], previous="")
    ref = {"total": "total" if "total" in fact else "limits",
           "invoice": "invoice" if row.invoice else "unchecked" if "unchecked" in fact else "limits",
           "change": "change" if "change" in fact else "scope", "ai": "ai"}[topic]
    item = fact.get(ref, {})
    title = TOPICS[topic]
    amount = item.get("value", "Check scope")
    reason = item.get("why", "Confirm the financial scope before comparing these periods.")
    if topic == "ai":
        reason = "Direct AI charges only. Infrastructure and other unclassified costs are outside this check."
    if topic == "invoice" and not row.invoice:
        amount = "Not checked"
        reason = "A matching invoice is needed before comparing pretax amounts."
    related = prior if topic == "change" else None
    return dict(review=row.pk, revision=row.revision, month=str(row.month), provider=row.provider,
                prior=related.pk if related else None, prior_revision=related.revision if related else None,
                title=title, amount=amount, reason=reason, ref=ref if item else "",
                invoice=row.invoice["digest"] if row.invoice and topic == "invoice" else "",
                usage=_ai_rows(row) if topic in ("ai", "change") else r["fingerprint"],
                previous=_ai_rows(related) if related else "")


def _revision(before, after):
    labels = {"invoice": "Invoice", "usage": "Recorded charges", "previous": "Prior charges"}
    changes = [label for key, label in labels.items() if before[key] != after[key]]
    if changes or before["amount"] != after["amount"]:
        return (", ".join(changes) or "Comparison scope") + " changed. " + (
            f"{before['amount']} → {after['amount']}." if before["amount"] != after["amount"]
            else f"The figure is still {after['amount']}. Check the revised source rows.")
    return ""


def _event(seat, case, action, note):
    case.save()
    CaseEvent.objects.create(watch_id=seat.workspace_id, case=case, actor=seat.pk,
                             action=action, note=note, basis=case.basis, turn=case.turn)
    ops.audit(seat, "case." + action)
    if action in ("create", "reopen"):
        close_book.invalidate(seat, case.source, f"Investigation {case.pk} opened.",
                              following=case.topic == "invoice")


def refresh(seat, saved):
    """Called under the same owner workspace lock and transaction as the accepted revision."""
    saved.month = date.fromisoformat(saved.summary["start"])
    close_book.invalidate(seat, saved, "Source evidence changed.", following=True)
    following = (saved.month.replace(day=28) + timedelta(days=4)).replace(day=1)
    items = ReviewCase.objects.filter(watch_id=seat.workspace_id, provider=saved.provider).filter(
        Q(month=saved.month) | Q(month=following, topic="change"))
    for case in items:
        row = saved if case.month == saved.month else _reviews(seat).get(pk=case.source_id)
        prior = _prior(seat, row) if row is saved else saved
        now = _snapshot(row, prior, case.topic)
        reason = _revision(case.basis, now)
        if case.topic == "close" and case.basis["review"] != row.pk:
            reason = "Check this revision against the current invoice and original records."
        if reason:
            case.turn += 1
            case.status, case.respond = "reopened", False
            case.source, case.basis = row, now
            _event(seat, case, "revision", reason + " Earlier findings remain in history.")


def compatible(row, prior):
    """The billing identities and boundary must allow a comparison in the existing ledger."""
    return prior is not None and full_history.trend(row.summary, prior) is not None


def related(items, row, prior):
    month = prior.month if compatible(row, prior) else None
    return [c for c in items if c.provider == row.provider and (
        c.month == row.month or (c.month == month and c.topic == "invoice"))]


def recorded_basis(seat, row, key):
    """A historical comparison has to be one the team actually reviewed."""
    if (not isinstance(key, str) or not key.isascii() or not key.isdecimal() or
            len(key) > 19 or not 0 < int(key) < 2**63 or key != str(int(key))):
        raise store.Conflict
    pk = int(key)
    month = (row.month - timedelta(days=1)).replace(day=1)
    prior = _reviews(seat).filter(provider=row.provider, month=month, pk=pk).first()
    if not prior:
        raise store.Conflict
    if (CaseEvent.objects.filter(watch_id=seat.workspace_id, basis__review=row.pk, basis__prior=pk).exists()
            or BriefIssue.objects.filter(watch_id=seat.workspace_id, review=row.pk, basis=pk).exists()):
        return prior
    raise store.Conflict


def _current(case):
    return next((r for r in reversed(list(case.responses.all()))
                 if r.turn == case.turn and r.finding in FINDINGS), None)


def _status(case, finding):
    if case.status == "resolved":
        return "Resolved"
    if finding and case.status not in ("disputed", "active"):
        return FINDINGS[finding.finding]
    return STATES[case.status]


def context(seat, old, prior):
    """No writes or personal contact data. The issuing service freezes this exact text."""
    months = [old.month, prior.month] if prior else [old.month]
    items = ReviewCase.objects.filter(watch_id=seat.workspace_id, provider=old.provider, month__in=months)
    note, count = note_for(related(items.prefetch_related("responses"), old, prior))
    path = f"/cases/?review={old.pk}" + ("&show=closed" if note and not count else "")
    return {"case_url": path, "case_count": count, "case_note": note}


def note_for(items):
    notes, count = [], 0
    for case in sorted(items, key=lambda c: c.pk):
        result = _current(case)
        count += int(case.status != "resolved")
        line = (f"Case {case.pk} · {case.month:%b %Y} · {TOPICS[case.topic]} · "
                f"{_status(case, result)} · Seat {case.assignee} · Due {case.due} UTC · Round {case.turn}\n"
                f"Evidence · review {case.basis['review']} v{case.basis['revision']} · {case.basis['amount']}")
        if result:
            b = result.basis
            line += (f"\nReviewer seat {result.actor} · {FINDINGS[result.finding]} · "
                     f"review {b['review']} v{b['revision']}")
            if b["prior"]:
                line += f" vs review {b['prior']} v{b['prior_revision']}"
        elif case.respond:
            line += "\nIndependent finding requested."
        notes.append(line)
    return "\n".join(notes), count


def _members(seat):
    return {s.pk: s for s in Membership.objects.filter(workspace_id=seat.workspace_id,
            user__is_active=True, role__in=("owner", "reviewer")).select_related("user").order_by("pk")}


def _name(members, seat_id):
    m = members.get(seat_id)
    return f"{m.user.get_full_name() or m.user.username} · Seat {seat_id}" if m else f"Former seat {seat_id}"


def _decorate(case, members, seat, today):
    case.result = _current(case)
    case.label = _status(case, case.result)
    case.closed = case.status == "resolved"
    case.overdue = not case.closed and case.due < today
    case.person = _name(members, case.assignee)
    case.inactive = case.assignee not in members
    case.mine = case.assignee == seat.pk
    case.can_respond = (seat.role == "reviewer" and case.mine and case.respond
                        and not case.result and not case.closed)
    case.activity = sorted([*case.events.all(), *case.responses.all()], key=lambda e: e.created, reverse=True)
    case.last = case.activity[0] if case.activity else None
    case.request_note = next((e.note for e in case.activity if e.turn == case.turn
                              and getattr(e, "action", None) == "clarify"), "")
    case.needs_owner = bool(case.result or case.inactive or case.status == "reopened" or
                            not case.respond and case.assignee != seat.pk)
    return case


def _binding(seat, case):
    return [seat.pk, seat.role, case.pk, case.turn, case.basis["review"],
            max((r.pk for r in case.events.all()), default=0),
            max((r.pk for r in case.responses.all()), default=0)]


def _checked(request, seat, binding):
    if (any(len(v) != 1 for _, v in request.POST.lists()) or
            _read(request, seat, PURPOSE)[1] != binding):
        raise store.Conflict


def _text(post, field, limit):
    value = post.get(field, "").strip()
    if not value or len(value) > limit or any(not (c.isprintable() or c in "\n\r\t") for c in value):
        raise ValueError(f"Add a {field} of 1–{limit} characters using plain text.")
    return value


def _assignment(case, post, members, today):
    target = next((s for s in members.values() if str(s.pk) == post.get("assignee")), None)
    if not target:
        raise ValueError("Select an active person in this workspace.")
    try:
        due = date.fromisoformat(post.get("due", ""))
        if due < today or due.isoformat() != post.get("due"):
            raise ValueError
    except ValueError:
        raise ValueError("Choose today or a later date in UTC.") from None
    case.due, case.assignee = due, target.pk
    case.respond = target.role == "reviewer" and post.get("respond") == "yes"
    return f"Seat {case.assignee} · Due {case.due} UTC · " + (
        "Response requested." if case.respond else "No reviewer response permission.")


def _change(request, seat, case, members, today):
    post = request.POST
    action = post.get("action")
    if seat.role != "owner" and (not case.can_respond or action != "respond"):
        raise PermissionDenied
    _checked(request, seat, _binding(seat, case))
    if case.closed != (action == "reopen"):
        raise store.Conflict
    if action == "assign":
        previous = case.assignee
        note = _assignment(case, post, members, today)
        if previous != case.assignee or case.respond or not case.result:
            case.turn += 1
            case.status = "assigned"
    else:
        note = _text(post, "note", 600)
        if action == "respond" and case.can_respond:
            finding = post.get("finding")
            if finding not in (*FINDINGS, "comment") or post.get("confirm") != "yes":
                raise ValueError("Choose your finding and confirm the linked evidence.")
            CaseResponse.objects.create(watch_id=seat.workspace_id, case=case, actor=seat.pk,
                                        turn=case.turn, finding=finding, note=note, basis=case.basis)
            ops.audit(seat, "case.response")
            return
        if action == "clarify":
            if case.inactive or members[case.assignee].role != "reviewer" or post.get("respond") != "yes":
                raise ValueError("Assign a reviewer and allow a reply to this question.")
            case.status, case.respond = "waiting", True
            case.turn += 1
        elif action == "resolve":
            if post.get("confirm") != "yes":
                raise ValueError("Confirm the recorded resolution. This does not approve payment.")
            if case.respond and not case.result:
                raise ValueError("Wait for the requested finding or withdraw the request by reassigning it.")
            case.status, case.respond = "resolved", False
        elif action == "reopen":
            case.turn += 1
            case.status, case.respond = "reopened", False
        elif action in ("waiting", "active", "disputed"):
            case.status = action
        elif action != "comment":
            raise PermissionDenied
    _event(seat, case, action, note)


ACTIONS = {
    "create": "Opened", "revision": "Reopened after revision", "assign": "Assignment updated",
    "reopen": "Reopened by owner", "clarify": "Clarification requested", "resolve": "Resolved",
    "comment": "Comment", "active": "Under investigation", "disputed": "Disputed",
    "waiting": "Awaiting evidence", **FINDINGS,
}


def _case(request, seat, items, pk, ctx, members, today):
    case = next((c for c in items if c.pk == pk), None)
    if not case:
        raise Http404
    if request.method == "POST":
        _change(request, seat, case, members, today)
        return redirect(f"/cases/{case.pk}/")
    for entry in case.activity:
        entry.by = _name(members, entry.actor)
        entry.label = ACTIONS[getattr(entry, "finding", None) or entry.action]
    ctx.update(case=case, findings=FINDINGS, token=_issue(request, seat, PURPOSE, _binding(seat, case)))
    return render(request, "case_detail.html", ctx)


def _list(request, seat, items, ctx, members, today):
    reviews = _reviews(seat).only("pk", "provider", "month", "revision").order_by("-month", "-pk")
    current = {}
    for row in reviews:
        current.setdefault((row.provider, row.month), row)
    menu = list(current.values())
    key = request.GET.get("review", "")
    row = next((r for r in menu if str(r.pk) == key), None)
    if key and not row:
        raise store.Conflict
    choices = []
    if row:
        prior = _prior(seat, row)
        ctx["selected"] = row
        if seat.role == "owner":
            choices = _choices(row, prior)
        ctx["previous"] = prior if compatible(row, prior) else None
        items = related(items, row, prior)
    if request.method == "POST":
        if seat.role != "owner":
            raise PermissionDenied
        if not row or request.POST.get("action") != "create":
            raise store.Conflict
        _checked(request, seat, [seat.pk, seat.role, row.pk, prior.pk if prior else None])
        topic = request.POST.get("topic")
        if topic not in dict(choices):
            raise ValueError("Choose an available finding.")
        if any(c.topic == topic and c.month == row.month for c in items):
            raise store.Conflict
        case = ReviewCase(watch_id=seat.workspace_id, month=row.month, provider=row.provider,
                          source=row, topic=topic, question=_text(request.POST, "question", 500),
                          status="assigned", basis=_snapshot(row, prior, topic))
        note = _assignment(case, request.POST, members, today)
        _event(seat, case, "create", note)
        return redirect(f"/cases/{case.pk}/")
    if row and seat.role == "owner":
        opened = {c.topic for c in items if c.month == row.month}
        choices = [item for item in choices if item[0] not in opened]
        ctx.update(token=_issue(request, seat, PURPOSE, [seat.pk, seat.role, row.pk, prior.pk if prior else None]))
    active = [c for c in items if not c.closed]
    attention = [c for c in active if c.can_respond or ctx["owner"] and (c.needs_owner or c.mine)]
    filters = {"open": active, "mine": attention,
               "late": [c for c in active if c.overdue], "closed": [c for c in items if c.closed]}
    chosen = request.GET.get("show", "open")
    if chosen not in filters:
        raise Http404
    ordered = sorted(filters[chosen], key=lambda c: (c.due, c.pk)) if chosen != "closed" else sorted(
        filters[chosen], key=lambda c: c.updated, reverse=True)
    ctx.update(items=ordered, menu=menu, selected=row, choices=choices, show=chosen,
               filters=[(k, label, len(filters[k])) for k, label in
                        [("open", "Open"), ("mine", "My attention"), ("late", "Overdue"), ("closed", "Resolved")]])
    return render(request, "case_list.html", ctx)


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def view(request, pk=None):
    seat = store.member(request.user, request.session)
    Workspace.objects.select_for_update().get(pk=seat.workspace_id)
    seat = store.member(request.user, request.session)
    seat.workspace = store._workspace(seat)
    members = _members(seat)
    today = timezone.now().date()
    ctx = dict(_context(seat, []), people=[(m.pk, _name(members, m.pk), m.role) for m in members.values()],
               seat=seat, today=today, suggested=today + timedelta(days=7))
    query = ReviewCase.objects.filter(watch_id=seat.workspace_id)
    if pk is not None:
        if not 0 < pk < 2**63:
            raise Http404
        query = query.filter(pk=pk)
    items = [_decorate(c, members, seat, today) for c in
             query.prefetch_related("events", "responses").order_by("pk")]
    try:
        if pk is not None:
            return _case(request, seat, items, pk, ctx, members, today)
        return _list(request, seat, items, ctx, members, today)
    except store.Conflict:
        transaction.set_rollback(True)
        return render(request, "case_changed.html", ctx, status=409)
    except ValueError as e:
        transaction.set_rollback(True)
        ctx["error"] = str(e)
        return render(request, "case_changed.html", ctx, status=422)


urlpatterns = [
    path("", view), path("<int:pk>/", view),
    path("style.css", asset, {"file": settings.ROOT / "enterprise/cases.css"}),
]
