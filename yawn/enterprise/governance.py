"""Owner controls, local directory fixture and non-owner account retirement."""
import sqlite3
from datetime import timedelta
from uuid import UUID

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from pilot import store
from pilot.views import _issue, _owner, _read
from . import administration, ops, retention
from .accounts import _identifier, retired_username
from .managed import confirmed
from .entitlements import seat_limit
from .models import DirectoryWatermark, Invitation, Membership, Revision, Workspace

DOWNLOAD_PURPOSE = "reviewer-downloads"
REVIEW_DAYS = (30, 90, 180, 365)
USER_SCHEMA = "urn:ietf:params:scim:schemas:core:2.0:User"


def may_export(member):
    return Membership.objects.filter(
        Q(role="owner") | Q(role="reviewer", can_export=True),
        pk=member.pk, user_id=member.user_id, user__is_active=True, workspace_id=member.workspace_id,
    ).exists()


@transaction.atomic
def sync_reviewer(owner, subject, resource, *, revision=None):
    """Apply a local SCIM User fixture to a previously matched test account.

    The local caller or isolated directory adapter supplies the owner seat
    and independently resolved local subject. Do not grant access based on email alone.
    """
    if (not isinstance(resource, dict) or set(resource) != {"schemas", "id", "userName", "active"}
            or resource["schemas"] != [USER_SCHEMA] or type(resource["active"]) is not bool
            or not isinstance(resource["id"], str)):
        raise ValueError("Expected a local directory User fixture.")
    try:
        external = UUID(resource["id"])
    except ValueError:
        raise ValueError("Use a UUID directory identifier.") from None
    user = User.objects.select_for_update(no_key=True).get(pk=subject.pk, is_active=True)
    workspace = store._workspace(owner, write=True)
    if user.username != resource["userName"] or not user.username.endswith(".test"):
        raise PermissionDenied
    seats = Membership.objects.filter(workspace=workspace)
    seat = seats.filter(user=user).first()
    if (seat and (seat.role != "reviewer" or seat.directory_id != external)
            or seats.filter(directory_id=external).exclude(user=user).exists()):
        raise PermissionDenied
    if revision is not None and (type(revision) is not int or not 0 < revision < 2**63):
        raise ValueError("Use a positive directory revision.")
    active = resource["active"]
    cursor = DirectoryWatermark.objects.filter(Q(external=external) | Q(user=user), workspace=workspace).first()
    if cursor:
        if cursor.user_id != user.pk or cursor.external != external:
            raise PermissionDenied
        # Legacy unversioned fixtures may withdraw a grant, never revive it.
        # An admin can remove a seat independently. A replay cannot undo that.
        if revision is None and (cursor.revision or active and not cursor.active):
            raise store.Conflict
        if revision is not None and (revision < cursor.revision or
                                    revision == cursor.revision and active != cursor.active):
            raise store.Conflict
        if active and cursor.active and not seat:
            raise store.Conflict
        if cursor.active == active and cursor.revision == (revision or 0):
            return
    else:
        cursor = DirectoryWatermark(workspace=workspace, user=user, external=external)
    cursor.revision, cursor.active = revision or 0, active
    cursor.save()
    if active and not seat:
        if seat_limit(workspace, user.username):
            raise PermissionDenied
        granted = Membership.objects.create(workspace=workspace, role="reviewer", user=user,
                                             directory_id=external, can_export=False)
        Invitation.objects.filter(workspace=workspace, email=user.username).delete()
        ops.audit(owner, "directory.provisioned", subject=granted.pk)
    elif not active:
        Invitation.objects.filter(workspace=workspace, email=user.username).delete()
        if seat:
            ops.audit(owner, "directory.removed", subject=seat.pk)
            seat.delete()
        else:
            ops.audit(owner, "directory.disabled")


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def manage(request):
    owner = _owner(request)
    workspace = owner.workspace = store._workspace(owner, write=True)
    today = timezone.now().date()
    if request.method == "POST":
        if request.POST.getlist("workspace") != [str(workspace.pk)]:
            raise PermissionDenied
        action = request.POST.getlist("action")
        if action in (["allow"], ["block"]):
            seat = get_object_or_404(Membership.objects.select_related("user"), workspace=workspace,
                                     role="reviewer", pk=_identifier(request, "membership"))
            if any(len(v) != 1 for _, v in request.POST.lists()) or not seat.user.is_active:
                raise PermissionDenied
            try:
                fingerprint = _read(request, owner, DOWNLOAD_PURPOSE)[1]
                if (seat.can_export == (action == ["allow"])
                        or fingerprint != administration._inventory(owner)["fingerprint"]):
                    raise store.Conflict
            except store.Conflict:
                return render(request, "changed.html", {
                    "business": workspace.name, "owner": True, "expired_access": True,
                }, status=409)
            seat.can_export = action == ["allow"]
            seat.save(update_fields=["can_export"])
            ops.audit(owner, "export.allowed" if seat.can_export else "export.blocked", subject=seat.pk)
            messages.success(request, "Brief download permission updated.")
        elif action == ["review"]:
            if request.POST.getlist("days") not in [[str(n)] for n in (0, *REVIEW_DAYS)]:
                raise PermissionDenied
            days = int(request.POST["days"])
            workspace.review_days = days
            workspace.review_due = today + timedelta(days=days) if days else None
            workspace.save(update_fields=["review_days", "review_due"])
            ops.audit(owner, "retention.reviewed")
            messages.success(request, "Retention review recorded. All saved periods remain available.")
        else:
            raise PermissionDenied
        return redirect("/governance/")
    inventory = administration._inventory(owner)
    return render(request, "governance.html", {
        "business": workspace.name, "workspace": workspace, "owner": True,
        "due": workspace.review_due and workspace.review_due <= today, "intervals": REVIEW_DAYS,
        "reviewers": [m for m in inventory["members"] if m.role == "reviewer"],
        "permission_token": _issue(request, owner, DOWNLOAD_PURPOSE, inventory["fingerprint"]),
    })


@login_required
@require_GET
@transaction.atomic
def records(request):
    owner = _owner(request)
    workspace = store._workspace(owner, write=True)
    if request.GET.getlist("workspace") != [str(workspace.pk)]:
        raise PermissionDenied
    if request.GET.getlist("generation") != [str(workspace.generation)]:
        return render(request, "changed.html", {"business": workspace.name, "owner": True}, status=409)
    periods = [{"revision": item.pk, "version": item.version, "evidence": item.data,
                "followup": item.followup}
               for item in store.history(owner)]
    ops.audit(owner, "records.exported")
    return JsonResponse({
        "schema": "yawn.periods.v1", "workspace": workspace.pk, "generation": workspace.generation,
        "exported_at": timezone.now(), "periods": periods,
        "notice": "Follow-up references may point to superseded revisions.",
    }, headers={"Content-Disposition": f'attachment; filename="periods-{workspace.pk}.json"'})


@transaction.atomic
def _deletion_scope(request, owner):
    owner.workspace = store._workspace(owner, write=True)
    return dict(
        token=(_issue(request, owner, "close", retention.closure_state(owner.workspace))
               if request.method == "GET" else request.POST["token"]),
        periods=Revision.objects.filter(workspace=owner.workspace).count(),
        inventory=retention.inventory(owner.workspace),
    )


@login_required
@require_http_methods(["GET", "POST"])
def close_workspace(request):
    owner = _owner(request)
    context = {"business": owner.workspace.name, "owner": True, "workspace": owner.workspace}
    if request.method == "GET":
        return render(request, "workspace_close.html", {**context, **_deletion_scope(request, owner)})
    try:
        generation, state = _read(request, owner, "close")
        if not state:
            raise store.Conflict
        if (request.POST.getlist("confirm") != ["yes"]
                or not confirmed(request, request.user, "delete")):
            return render(request, "workspace_close.html", {
                **context, **_deletion_scope(request, owner),
                "error": "Confirm deletion and verify your identity.",
            }, status=422)
        retention.erase(owner, generation, closing=state)
    except store.Conflict:
        return render(request, "workspace_close.html", {
            **context, "error": "This confirmation expired or the workspace changed. Review it again.",
        }, status=409)
    except (DatabaseError, RuntimeError, sqlite3.Error, OSError):
        ops.observe("purge_failed")
        return render(request, "workspace_close.html", {
            **context, "error": "Deletion could not be confirmed. Ask the local operator to check the receipt.",
        }, status=503)
    ops.observe("purge_complete")
    request.session.pop("workspace", None)
    request.session.pop("workspace_seat", None)
    messages.success(request, "Workspace deleted. Your account and other workspaces are unchanged.")
    return redirect("/choose/")


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def closure(request):
    user = get_object_or_404(User.objects.select_for_update(no_key=True), pk=request.user.pk, is_active=True)
    seats = Membership.objects.filter(user=user)
    if request.method == "POST":
        # Serialize with team transfers, then re-read ownership before removing any seat.
        list(Workspace.objects.select_for_update().filter(pk__in=seats.values("workspace_id"))
             .order_by("pk").values_list("pk", flat=True))
    owns = seats.filter(role="owner").exists()
    context = {"closing": True, "owns": owns, "count": seats.count()}
    if request.method == "POST":
        if owns:
            raise PermissionDenied
        if (request.POST.getlist("confirm") != ["yes"]
                or not confirmed(request, user, "close")):
            context["error"] = "Confirm closure and verify your identity."
            return render(request, "governance.html", context, status=422)
        for seat in seats:
            ops.audit(seat, "account.closed")
        Invitation.objects.filter(email=user.username).delete()
        seats.delete()
        user.is_active = False
        user.username = retired_username(user.username)
        user.first_name = user.last_name = user.email = ""
        user.set_unusable_password()
        user.save(update_fields=["password", "is_active", "username", "first_name", "last_name", "email"])
        logout(request)
        messages.success(request, "Local account closed. Workspace billing records are unchanged.")
        return redirect("/login/")
    return render(request, "governance.html", context)


urlpatterns = [
    path("governance/", manage),
    path("governance/records/", records),
    path("closure/", closure),
    path("workspace/close/", close_workspace),
]
