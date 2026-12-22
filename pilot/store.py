"""Tenant-scoped access to the last accepted version of two billing periods.

Only pass a validated server preview to save. Parsing, signing and comparison
take place outside the transaction. SQLite starts each transaction IMMEDIATE,
so the generation check, current membership check and write are serialized.
"""

from datetime import date

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404

from django.apps import apps

BUSINESSES = apps.is_installed("enterprise")
if BUSINESSES:
    from enterprise.models import Audit, Membership, Revision, Workspace
    from django.db import connection
else:
    from .models import Membership, Revision


class Conflict(Exception):
    """Start a fresh review before changing this workspace."""


def _members():
    return Membership.objects.select_related("workspace").filter(
        user__is_active=True, role__in=["owner", "reviewer"]
    )


def member(user, session=None):
    if not user.is_authenticated:
        raise PermissionDenied
    try:
        query = _members()
        if BUSINESSES:
            query = query.filter(workspace_id=session.get("workspace"))
        return query.get(user=user)
    except Membership.DoesNotExist:
        raise PermissionDenied from None


def _workspace(m, *, write=False):
    if BUSINESSES and write:
        Workspace.objects.select_for_update().get(pk=m.workspace_id)
    # Recheck after any expensive preview work, including role or tenant changes.
    try:
        current = _members().get(pk=m.pk, user_id=m.user_id, workspace_id=m.workspace_id)
    except Membership.DoesNotExist:
        raise PermissionDenied from None
    if write and current.role != "owner":
        raise PermissionDenied
    if BUSINESSES:
        # Transaction-local, even when a pooled connection changes users.
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('spend.business', %s, true), "
                           "set_config('spend.actor', %s, true)",
                           [str(current.workspace_id), str(current.user_id)])
    return current.workspace


@transaction.atomic
def history(m):
    return list(Revision.objects.filter(workspace=_workspace(m)).order_by("-pk"))


@transaction.atomic
def get(m, pk):
    if not isinstance(pk, int) or not 0 < pk < 2**63:
        raise Http404
    try:
        return Revision.objects.get(workspace=_workspace(m), pk=pk)
    except Revision.DoesNotExist:
        raise Http404 from None


def _advance(workspace, generation):
    if workspace.generation != generation:
        raise Conflict
    workspace.generation += 1
    workspace.save(update_fields=["generation"])


@transaction.atomic
def save(m, generation, data):
    workspace = _workspace(m, write=True)
    start, end = date.fromisoformat(data["start"]), date.fromisoformat(data["end"])
    prior = None
    for revision in Revision.objects.filter(workspace=workspace):
        if revision.data == data:
            return revision  # retry after a successful commit with a lost response
        if (revision.start, revision.end) == (start, end):
            prior = revision
            continue
        if (
            revision.data["currency"] != data["currency"]
            or revision.end - revision.start != end - start
            or not (end < revision.start or start > revision.end)
        ):
            raise Conflict
    if prior is None and Revision.objects.filter(workspace=workspace).count() >= 2:
        raise Conflict
    _advance(workspace, generation)
    version = 1
    if prior is not None:
        version = prior.version + 1
        prior.delete()
    if BUSINESSES:
        Audit.objects.create(workspace=workspace, actor_id=m.user_id,
                             action="Period replaced" if prior else "Period saved")
    return Revision.objects.create(
        workspace=workspace, start=start, end=end, data=data, version=version
    )


@transaction.atomic
def erase(m, generation):
    workspace = _workspace(m, write=True)
    # Keep the watermark even when there was no data yet. Previously issued
    # preview forms must not be able to repopulate an empty workspace.
    _advance(workspace, generation)
    Revision.objects.filter(workspace=workspace).delete()
    if BUSINESSES:
        Audit.objects.create(workspace=workspace, actor_id=m.user_id, action="Billing data deleted")
