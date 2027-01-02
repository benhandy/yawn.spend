"""Transactional, owner-only local receipt. This module has no outbound transport."""
from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.mail import EmailMessage
from django.db import transaction
from django.utils import timezone

from pilot import store
from . import ops
from .models import BudgetEvent, DeliveryBox

RETRIES = 3


def enabled():
    return getattr(settings, "STAGE_REHEARSAL", False)


def read(seat):
    if not enabled() or seat.role != "owner":
        return None
    return DeliveryBox.objects.filter(watch_id=seat.workspace_id, seat_id=seat.pk).first() or {
        "version": "new", "enabled": False}


def _save(box, now, status, **receipt):
    box.history = [dict(at=now.isoformat(timespec="seconds"), status=status, **receipt), *box.history[:29]]
    box.version = uuid4()
    box.save()


def _clear(box):
    box.pending = box.due = None
    box.failures = 0


@transaction.atomic
def change(seat, action, version, now):
    if not enabled():
        raise PermissionDenied
    workspace = store._workspace(seat, write=True)
    box = DeliveryBox.objects.filter(watch_id=workspace.pk).first()
    if version != (str(box.version) if box else "new") or box and box.seat_id != seat.pk:
        raise store.Conflict
    if action == "enable" and not (box and box.enabled):
        box = box or DeliveryBox(watch_id=workspace.pk, seat_id=seat.pk)
        box.enabled = True
        status = "Local copies enabled"
    elif action == "disable" and box and box.enabled:
        box.enabled = False
        _clear(box)
        status = "Local copies off"
    elif action == "retry" and box and box.enabled and box.pending and box.due is None:
        box.due, box.failures = now, 0
        status = "Retry queued"
    else:
        raise store.Conflict
    _save(box, now, status)
    ops.audit(seat, "delivery." + action)


def issue(seat, event):
    """Inside the budget transaction. Only the existing warning policy can enqueue."""
    if not enabled():
        return
    box = DeliveryBox.objects.filter(watch_id=seat.workspace_id, seat_id=seat.pk, enabled=True).first()
    if not box:
        return
    state = event.snapshot
    if not _current(state):
        if box.pending:
            _cancel(box, event.at)
    elif state["notice"] and event.pk != box.pending:
        if box.pending:
            box.history.insert(0, dict(at=event.at.isoformat(timespec="seconds"),
                                       status="Superseded by a newer warning", revision=box.pending))
        box.pending, box.due, box.failures = event.pk, event.at, 0
        _save(box, event.at, "Queued", revision=event.pk)


def _current(state):
    return state["active"] and not state["acknowledged"] and not state["policy"].get("paused")


def _capture(revision):
    # Explicit transport, independent of EMAIL_BACKEND. Only a redacted, bounded
    # receipt survives commit. No process-global outbox and no external send.
    if (settings.STATE / "mail.paused").exists():
        raise OSError
    message = EmailMessage("Budget review requested", "Sign in to check your latest budget and reporting coverage.",
                           "review@local.invalid", ["owner@local.invalid"],
                           headers={"Message-ID": f"<review-{revision}@local.invalid>"})
    encoded = message.message()
    return dict(subject=str(encoded["Subject"]), message_id=str(encoded["Message-ID"]), body=message.body)


@transaction.atomic
def tick(seat, *, now=None):
    if not enabled() or ops.paused():
        return False
    now = now or timezone.now()
    workspace = store._workspace(seat, write=True)
    box = DeliveryBox.objects.filter(watch_id=workspace.pk, enabled=True, due__lte=now).first()
    if not box:
        return False
    latest = BudgetEvent.objects.filter(workspace=workspace).order_by("-pk").first()
    if not latest or box.seat_id != seat.pk or not _current(latest.snapshot):
        if box.seat_id != seat.pk:
            box.delete()
        else:
            _cancel(box, now)
        return True
    revision = box.pending
    try:
        receipt = _capture(revision)
    except OSError:
        box.failures += 1
        box.due = now + timedelta(minutes=2 ** (box.failures - 1)) if box.failures < RETRIES else None
        _save(box, now, "Retry scheduled" if box.due else "Delivery stopped", revision=revision)
        ops.audit(seat, "delivery.failed")
    else:
        _clear(box)
        _save(box, now, "Local copy saved", revision=revision, **receipt)
        ops.audit(seat, "delivery.captured")
    return True


def _cancel(box, now):
    _clear(box)
    _save(box, now, "Closed before delivery")
