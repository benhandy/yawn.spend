"""Workspace owners can review exit tasks and take a bounded, redacted snapshot."""
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from pilot import store
from pilot.views import _owner
from . import ops, retention
from .accounts import _pending
from .models import Audit, ImportJob, Membership, Revision

LIMIT = 50
# Never pass through unknown action text or the external deletion ledger reference.
ACTIONS = {
    "pilot.start", "pilot.cancel", "pilot.close", "pilot.renew", "pilot.restart", "pilot.review",
    "capacity.read", "capacity.saved", "duration.read", "investigation.opened", "investigation.updated",
    "export.blocked", "export.allowed", "records.exported", "retention.reviewed",
    "account.closed", "directory.provisioned", "directory.removed", "repeat.groups",
    "repeat.single", "repeat.separate",
    "workspace.created", "reviewer.invited", "invitation.cancelled", "reviewer.joined",
    "reviewer.removed", "ownership.transferred", "review.read", "preview.read",
    "import.queued", "Period saved", "Period replaced", "brief.exported",
    "Billing data deleted", "purge.failed", "access.snapshot.generated",
}


def _snapshot(member):
    # Serialize with changes to ownership, reviewer seats and saved billing periods.
    workspace = store._workspace(member, write=True)
    reviewers = Membership.objects.filter(workspace=workspace, role="reviewer")
    return {
        "workspace": workspace.pk,
        "generated_at": timezone.now(),
        "reviewer_seats": reviewers.count(),
        "pending_invitations": _pending().filter(workspace=workspace).count(),
        "saved_periods": Revision.objects.filter(workspace=workspace).count(),
        "import_records": ImportJob.objects.filter(workspace=workspace).count(),
    }


@login_required
@require_GET
@transaction.atomic
def review(request):
    member = _owner(request)
    snapshot = _snapshot(member)
    return render(request, "access_review.html", {
        "business": member.workspace.name, "owner": True, "snapshot": snapshot, "limit": LIMIT,
        "inventory": retention.inventory(member.workspace),
    })


@login_required
@require_GET
@transaction.atomic
def export(request):
    member = _owner(request)
    if request.GET.getlist("workspace") != [str(member.workspace_id)]:
        raise PermissionDenied
    snapshot = _snapshot(member)
    events = list(Audit.objects.filter(workspace_id=member.workspace_id,
                                       created__lte=snapshot["generated_at"])
                  .order_by("-created", "-pk").values("created", "action")[:LIMIT + 1])
    snapshot["truncated"] = len(events) > LIMIT
    snapshot["events"] = [
        {"created": row["created"], "action": row["action"] if row["action"] in ACTIONS else "redacted"}
        for row in events[:LIMIT]
    ]
    ops.audit(member, "access.snapshot.generated")
    return JsonResponse(snapshot, headers={
        "Content-Disposition": f'attachment; filename="access-{member.workspace_id}.json"',
    })
