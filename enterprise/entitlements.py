"""Optional free-plan rehearsal. Keep quotas separate from billing decisions."""
import os
from datetime import timedelta

from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone

from .models import Audit, Invitation, Membership


def limit(name):
    value = os.environ.get("YAWN_FREE_" + name)
    if value is None:
        return None
    if not (value.isascii() and value.isdecimal() and 1 <= len(value) <= 6 and int(value)):
        raise ImproperlyConfigured(f"YAWN_FREE_{name} must be a positive integer up to 999999")
    return int(value)


def owner_limit(user):
    """Caller holds the receiving user's lock."""
    cap = limit("WORKSPACES")
    if cap and Membership.objects.filter(user=user, role="owner").count() >= cap:
        return "Your workspace limit is reached. Open an existing workspace or transfer ownership."


def seat_limit(workspace, address):
    """An unexpired invitation already reserves one reviewer place."""
    cap = limit("REVIEWERS")
    if cap:
        pending = Invitation.objects.filter(
            workspace=workspace, created__gt=timezone.now() - timedelta(days=7))
        seats = Membership.objects.filter(workspace=workspace, role="reviewer")
        if not pending.filter(email=address).exists() and seats.count() + pending.count() >= cap:
            return "All reviewer places are taken. Check active members and pending invitations."


def import_limit(workspace):
    """Under the workspace lock, after idempotency and before creating the job."""
    cap = limit("IMPORTS")
    if cap:
        start = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        queued = Audit.objects.filter(workspace=workspace, action="import.queued", created__gte=start)
        if queued.count() >= cap:
            return ("This workspace reached its monthly preview limit. It resets on the first "
                    "of the month (UTC). You can still review and download saved results.")
