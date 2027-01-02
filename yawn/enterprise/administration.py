"""Owner access decisions and bounded, workspace-specific audit history."""
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
import json
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import redirect, render
from django.urls import path
from django.views.decorators.http import require_http_methods, require_GET

from pilot import store
from pilot.urls import asset
from pilot.views import _context, _issue, _owner, _read
from . import ops
from .accounts import _pending
from .models import Audit, CaseResponse, Membership, ReviewCase

PURPOSE = "workspace-access-review"
REVIEW_INTERVAL = timedelta(days=90)
PAGE, EXPORT = 25, 1000
# Fixed event names only. Never echo an unknown action or a deletion receipt.
GROUPS = {
    "Access": {
        "workspace.created": "Workspace created", "workspace.entered": "Opened workspace",
        "access.reviewed": "Access review recorded", "access.exported": "Activity history downloaded",
        "access.snapshot.generated": "Access snapshot downloaded", "account.closed": "Account closed",
        "reviewer.joined": "Reviewer joined", "reviewer.invited": "Reviewer invited",
        "reviewer.removed": "Reviewer removed", "invitation.cancelled": "Invitation cancelled",
        "ownership.transferred": "Ownership transferred", "export.allowed": "Brief downloads allowed",
        "export.blocked": "Brief downloads blocked", "directory.provisioned": "Directory seat added",
        "directory.removed": "Directory seat removed", "directory.disabled": "Directory access disabled",
        "directory.delegated": "Temporary directory access issued", "directory.revoked": "Directory client stopped",
    },
    "Financial reviews": {
        "cost.recorded": "Monthly charges saved", "cost.matched": "Invoice check saved",
        "cost.issued": "Monthly brief issued", "cost.export": "Monthly brief downloaded",
        "Period saved": "Statement saved", "Period replaced": "Statement replaced",
        "brief.exported": "Statement brief downloaded", "import.queued": "Import queued",
        "preview.read": "Preview opened", "review.read": "Review opened",
        "monitor.export": "Budget exported", "capacity.saved": "Capacity plan saved",
        "capacity.read": "Capacity plan opened", "duration.read": "Duration checked",
        "repeat.groups": "Repeated groups reviewed", "repeat.single": "Single charge confirmed",
        "repeat.separate": "Separate charges confirmed",
    },
    "Investigations": {
        "case.create": "Investigation opened", "case.assign": "Case reassigned or due date changed",
        "case.comment": "Case comment added", "case.resolve": "Case resolved",
        "case.reopen": "Owner reopened case", "case.revision": "Evidence change reopened case",
        "case.active": "Investigation started", "case.waiting": "Awaiting evidence",
        "case.disputed": "Case disputed", "case.response": "Reviewer responded",
        "case.clarify": "Clarification requested", "investigation.opened": "Statement question opened",
        "investigation.updated": "Statement question updated",
    },
    "Close": {
        "close.closed": "Month closed", "close.reopened": "Close reopened",
        "close.returned": "Close returned for review", "close.target": "Close target changed",
        "close.export": "Close record downloaded",
        "year.exported": "Year in review downloaded",
    },
    "Data controls": {
        "retention.reviewed": "Retention reviewed", "records.exported": "Spending records downloaded",
        "monthly.exported": "Monthly evidence archive generated",
        "Billing data deleted": "Billing data deleted", "purge.failed": "Deletion incomplete",
        "source.disconnected": "Scheduled source disconnected",
    },
}
LABELS = {k: text for group in GROUPS.values() for k, text in group.items()}
ACCESS_CHANGES = set(GROUPS["Access"]) - {
    "workspace.entered", "access.exported", "access.snapshot.generated", "access.reviewed",
}


def label(action):
    return LABELS.get(action, "Details withheld")


def _inventory(owner):
    scope = owner.workspace
    people = list(Membership.objects.filter(workspace=scope).select_related("user").order_by("pk"))
    seats = {m.pk: m for m in people}
    for m in people:
        m.assigned = m.awaiting = 0
    results = CaseResponse.objects.filter(case_id=OuterRef("pk"), turn=OuterRef("turn")).exclude(finding="comment")
    questions = list(ReviewCase.objects.filter(watch_id=scope.pk).exclude(status="resolved")
                     .annotate(answered=Exists(results)).order_by("pk"))
    unassigned = []
    for case in questions:
        person = seats.get(case.assignee)
        if not person or not person.user.is_active:
            unassigned.append(case)
        else:
            person.assigned += 1
            person.awaiting += int(case.respond and not case.answered and person.role == "reviewer")
    invites = list(_pending().filter(workspace=scope).order_by("pk").values_list("pk", flat=True))
    events = Audit.objects.filter(workspace=scope)
    review = events.filter(action="access.reviewed").order_by("-pk").first()
    changed = events.filter(action__in=ACCESS_CHANGES).order_by("-pk").values_list("pk", flat=True).first()
    snapshot = [
        [owner.pk, review.pk if review else None, changed], invites,
        [[m.pk, m.user_id, m.user.is_active, m.role, m.can_export, bool(m.directory_id)] for m in people],
        [[c.pk, c.assignee, c.turn, c.respond, c.answered] for c in questions],
    ]
    due = review.created + REVIEW_INTERVAL if review else None
    return dict(members=people, unassigned=unassigned, invited=len(invites), review=review,
                access_due=due, overdue=bool(due and due <= datetime.now(timezone.utc)),
                enabled=sum(m.role == "reviewer" and m.can_export and m.user.is_active for m in people),
                access_changed=bool(review and changed and changed > review.pk),
                fingerprint=sha256(json.dumps(snapshot).encode()).hexdigest())


def _change(request, owner, inventory):
    post = request.POST
    if any(len(v) != 1 for _, v in post.lists()) or post.get("confirm") != "yes":
        raise PermissionDenied
    if _read(request, owner, PURPOSE)[1] != inventory["fingerprint"]:
        raise store.Conflict
    action = post.get("action")
    if action == "review":
        ops.audit(owner, "access.reviewed")
        messages.success(request, "Access review recorded for this workspace.")
    else:
        seat = next((m for m in inventory["members"] if m.role == "reviewer"
                     and str(m.pk) == post.get("seat")), None)
        if not seat:
            raise PermissionDenied
        if action == "remove":
            ops.audit(owner, "reviewer.removed", subject=seat.pk)
            seat.delete()
            messages.success(request, "Access removed. Check open cases before assigning someone else.")
        elif action in ("allow", "block") and seat.user.is_active and seat.can_export != (action == "allow"):
            seat.can_export = action == "allow"
            seat.save(update_fields=["can_export"])
            ops.audit(owner, "export.allowed" if seat.can_export else "export.blocked", subject=seat.pk)
            messages.success(request, "Brief permission changed. Earlier copies stay with the recipient.")
        else:
            raise PermissionDenied
    return redirect("/administration/")


def _number(value):
    if not value.isascii() or not value.isdecimal() or len(value) > 19 or not 0 < int(value) < 2**63:
        raise ValueError
    return int(value)


def _history(request, owner, *, downloading=False):
    fields = request.GET
    allowed = {"group", "from", "through", "seat", "before", "workspace", "mark"}
    if set(fields) - allowed or any(len(v) != 1 for _, v in fields.lists()):
        raise ValueError
    workspace = str(owner.workspace_id)
    if fields.get("workspace", "" if downloading else workspace) != workspace:
        raise PermissionDenied
    events = Audit.objects.filter(workspace=owner.workspace)
    mark = fields.get("mark")
    if mark:
        start = _number(mark)
        if not events.filter(pk=start).exists():
            raise ValueError
        events = events.filter(pk__lte=start)
    elif downloading:
        raise ValueError
    else:
        start = events.order_by("-pk").values_list("pk", flat=True).first()
    filters = {k: fields.get(k, "") for k in ("group", "from", "through", "seat")}
    group = filters["group"]
    if group:
        if group not in GROUPS:
            raise ValueError
        events = events.filter(action__in=GROUPS[group])
    for field, comparison in (("from", "created__gte"), ("through", "created__lte")):
        value = filters[field]
        if value:
            day = date.fromisoformat(value)
            if day.isoformat() != value:
                raise ValueError
            instant = datetime.combine(day, time.min if field == "from" else time.max, tzinfo=timezone.utc)
            events = events.filter(**{comparison: instant})
    if filters["through"] and filters["from"] > filters["through"]:
        raise ValueError
    if filters["seat"]:
        events = events.filter(actor_seat=_number(filters["seat"]))
    if "before" in fields:
        if downloading:
            raise ValueError
        events = events.filter(pk__lt=_number(fields["before"]))
    limit = EXPORT if downloading else PAGE
    records = list(events.order_by("-pk")[:limit + 1])
    items = [dict(event=e.pk, utc=e.created.isoformat(), when=e.created, actor=e.actor_seat,
                  subject=e.subject_seat, action=label(e.action)) for e in records[:limit]]
    params = urlencode(dict(filters, workspace=workspace, mark=start))
    return dict(items=items, more=len(records) > limit, filters=filters, groups=list(GROUPS),
                params=params, max_export=EXPORT, mark=start, earlier="before" in fields)


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def administration(request):
    owner = _owner(request)
    owner.workspace = store._workspace(owner, write=True)
    inventory = _inventory(owner)
    ctx = _context(owner, [])
    if request.method == "POST":
        try:
            return _change(request, owner, inventory)
        except store.Conflict:
            return render(request, "changed.html", {**ctx, "expired_access": True}, status=409)
    try:
        audit = _history(request, owner)
    except ValueError:
        return HttpResponseBadRequest("Invalid activity filter. Open Team to start again.")
    ctx.update(inventory, **audit, token=_issue(request, owner, PURPOSE, inventory["fingerprint"]),
               workspace=owner.workspace, today=datetime.now(timezone.utc).date())
    return render(request, "administration.html", ctx)


@login_required
@require_GET
@transaction.atomic
def export(request):
    owner = _owner(request)
    owner.workspace = store._workspace(owner, write=True)
    try:
        audit = _history(request, owner, downloading=True)
    except ValueError:
        return HttpResponseBadRequest("Invalid activity filter. Refresh the access review.")
    if audit["more"]:
        return JsonResponse({"error": f"Over {EXPORT} events. Narrow the date range or activity."}, status=422)
    for item in audit["items"]:
        del item["when"]
    ops.audit(owner, "access.exported")
    return JsonResponse(dict(schema="yawn.activity.v1", workspace=owner.workspace_id,
                        snapshot_through=audit["mark"], filters=audit["filters"], events=audit["items"]),
                        headers={"Content-Disposition": 'attachment; filename="workspace-activity.json"'})


urlpatterns = [
    path("", administration), path("export/", export),
    path("style.css", asset, {"file": settings.ROOT / "enterprise/administration.css"}),
]
