"""One monitored contract per workspace. All timestamps and day cutoffs are UTC."""
from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone

from pilot import store
from . import ops, watch_math
from .models import BudgetWatch, BudgetEvent, Membership, UsageSource

ACTIVE = {"missing", "stale", "threshold", "projected", "over"}
IDENTITY = ("scope", "start", "end", "kind", "synthetic")
INTERVALS = (1, 15, 60, 1440)
RETRY = "The last scheduled check failed. The previous result is historical. A retry is scheduled."


def _history(workspace):
    return BudgetEvent.objects.filter(workspace=workspace).order_by("-pk")


def _snapshot(event):
    if event is None:
        return dict(version=0, policy={}, result={}, rows=[], acknowledged=False,
                    note="", active=False, archived=False, notice="", delivery="", peak=0)
    return dict(event.snapshot, version=event.pk, at=event.at.isoformat(), action=event.action)


@transaction.atomic
def read(seat, *, history_limit=30):
    """Use one revision on the spending page, retain fuller history for the monitor."""
    if not 1 <= history_limit <= 30:
        raise ValueError("Choose from one to thirty monitoring revisions.")
    workspace = store._workspace(seat)
    schedule = BudgetWatch.objects.filter(workspace=workspace).first()
    owner = Membership.objects.filter(pk=seat.pk, workspace=workspace, role="owner").exists()
    history = [_snapshot(event) for event in _history(workspace)[:history_limit]]
    if not owner:
        for item in history:
            item["notice"] = item["delivery"] = ""
    state = history[0] if history else _snapshot(None)
    return dict(state, history=history,
                checked=schedule.checked.isoformat() if schedule and schedule.checked else "",
                due=schedule.due.isoformat() if schedule and schedule.due else "",
                error=RETRY if schedule and schedule.failures else "")


def _transition(old, policy, result, corrected):
    """Notify once per transition. Remember the high band to avoid sawtooth repeats."""
    prior = old["result"]
    status = result["status"]
    active = status in ACTIVE
    band = result.get("risk_band", 0)
    continuing = prior.get("status") == status
    peak = max(band, old["peak"]) if continuing else band
    # Keep independent high-water marks. A large pace spike should never mask
    # a worsening primary forecast or the first urgent intervention window.
    previous = old.get("outlook_peak", 0) if continuing else 0
    outlook = result.get("outlook_band", 0)
    urgent = status == "projected" and result.get("urgent", False)
    was_urgent = continuing and old.get("urgent_seen", False)
    message = ""
    if corrected:
        message = "Corrected evidence"
    elif status == "closed" and result["reached"] and prior.get("status") != status:
        message = "Cycle closed"
    elif prior.get("status") != status:
        if active:
            message = "Attention needed"
        elif old["active"] and status != "paused":
            message = "Cycle closed" if status == "closed" else "Review updated"
    elif active and (band > old["peak"] or (result.get("reached") and not prior.get("reached"))):
        message = "Risk increased"
    elif active and (outlook > previous and result.get("outlook_risk")
                     or result.get("exhausted") and not prior.get("exhausted")):
        message = "Risk increased"
    elif urgent and not was_urgent:
        message = "Review now"
    elif active and any(policy.get(k) != old["policy"].get(k) for k in ("limit", "threshold", "rate")):
        message = "Budget terms changed"
    if message:
        message += " · " + result["headline"]
    return dict(active=active, peak=peak, notice=message,
                outlook_peak=max(previous, outlook), urgent_seen=urgent or was_urgent,
                delivery="Local simulation · no email sent" if message else "",
                acknowledged=active and old["acknowledged"] and not message)


def _record(seat, action, now, snapshot):
    BudgetEvent.objects.create(workspace_id=seat.workspace_id, action=action, at=now, snapshot=snapshot)
    ops.audit(seat, "budget." + action)
    if snapshot["notice"]:
        ops.audit(seat, "budget.notice")


def _check(seat, schedule, old, policy, rows, action, now, corrected=False, provenance=None):
    synthetic = policy.get("synthetic", False)
    if synthetic is True:
        if policy["scope"] != "Northstar / production" or policy["kind"] != "USD":
            raise ValueError("Start a separate budget for this source.")
        if not policy["paused"]:
            from .watch_input import sample_rows
            rows = sample_rows(policy, now.date())
            if rows[:len(old["rows"])] != old["rows"]:
                raise ValueError("The sample no longer matches the accepted daily evidence.")
    result = watch_math.evaluate(policy, rows, now.date())
    changed = (policy, rows, result) != (old["policy"], old["rows"], old["result"])
    if changed:
        state = _transition(old, policy, result, corrected)
        state.update(policy=policy, rows=rows, result=result, note=old["note"], archived=False,
                     followup=old.get("followup", ""), original=old.get("original") or (
                         {"at": now.date().isoformat(), "value": result["projected"],
                          "outlook": result["outlook"], "outlook_exact": result["outlook_exact"],
                          "method": result["method"], "limit": policy["limit"]}
                         if result.get("projected") else {}))
        if action != "import":
            provenance = old.get("provenance")
        if provenance:
            state["provenance"] = provenance
        _record(seat, action, now, state)
    elif action == "run":
        ops.audit(seat, "budget.unchanged")
    schedule.checked = now
    schedule.due = None if policy["paused"] or result["status"] == "closed" else (
        now + timedelta(minutes=policy["interval"]))
    schedule.failures = 0
    schedule.save()


@transaction.atomic
def change(seat, version, action, payload, *, now=None, provenance=None):
    workspace = store._workspace(seat, write=True)
    now = now or timezone.now()
    event = _history(workspace).first()
    old = _snapshot(event)
    if old["version"] != version:
        raise ValueError("This budget changed. Reload it before continuing.")
    policy = old["policy"].copy()
    rows = old["rows"]
    if not policy and action != "save":
        raise ValueError("Set up the budget first.")
    schedule, _ = BudgetWatch.objects.get_or_create(workspace=workspace)
    corrected = False
    if action == "save":
        if policy and any(policy.get(k, False) != payload.get(k, False) for k in IDENTITY):
            raise ValueError("Archive this cycle before changing its dates, source, unit or scope.")
        if payload.get("interval") not in INTERVALS:
            raise ValueError("Select a monitoring interval.")
        policy = dict(payload, paused=policy.get("paused", False))
    elif action == "import":
        if policy.get("synthetic") or policy["paused"] or ops.paused():
            raise ValueError("Manual imports are unavailable for a simulated feed or paused monitor.")
        if not provenance and UsageSource.objects.filter(workspace=workspace).exists():
            raise ValueError("Disconnect the scheduled source before importing manually.")
        rows = payload["rows"]
        if not rows or len(rows) < len(old["rows"]):
            raise ValueError("Include all previously accepted dates in this snapshot.")
        corrected = old["rows"] != rows[:len(old["rows"])]
        if corrected and payload.get("corrected") is not True:
            raise ValueError("Prior usage changed. Check the source and confirm the correction.")
    elif action in ("pause", "resume"):
        policy["paused"] = action == "pause"
    elif action in ("ack", "note", "archive"):
        state = dict(event.snapshot, notice="", delivery="")
        if action == "archive":
            state = dict(policy={}, rows=[], result={}, note="", acknowledged=False,
                         active=False, archived=True, peak=0, notice="", delivery="")
            if UsageSource.objects.filter(workspace=workspace).delete()[0]:
                ops.audit(seat, "source.disconnected")
            schedule.due = schedule.checked = None
            schedule.failures = 0
            schedule.save()
        elif action == "ack":
            if (not old["active"] or old["acknowledged"] or schedule.failures
                    or not schedule.checked or schedule.checked.date() != now.date()
                    or not schedule.due or now > schedule.due + timedelta(minutes=1)):
                raise ValueError("Check the current warning before acknowledging it.")
            state["acknowledged"] = True
        else:
            note = payload["note"].strip()
            if not 1 <= len(note) <= 500:
                raise ValueError("Enter a follow-up of up to 500 characters.")
            followup = payload.get("followup", "")
            if followup:
                try:
                    day = date.fromisoformat(followup)
                except (ValueError, TypeError):
                    raise ValueError("Choose a valid follow-up date.") from None
                if day < now.date() or day.isoformat() != followup:
                    raise ValueError("Choose today or a later UTC date for the follow-up.")
            state.update(note=note, followup=followup)
        _record(seat, action, now, state)
        return read(seat)
    elif action != "run":
        raise ValueError("Choose a monitoring action.")
    if action in ("pause", "resume", "save"):
        UsageSource.objects.filter(workspace=workspace, paused=False).update(
            due=None if policy["paused"] else now)
    _check(seat, schedule, old, policy, rows, action, now, corrected, provenance)
    return read(seat)


@transaction.atomic
def tick(seat, *, now=None):
    """Claim, evaluate and publish under one short workspace lock, without I/O.

    No external side effects occur in this transaction. A process failure keeps
    the old due time and no partial event. A second worker rechecks the cursor
    after waiting for the same lock and cannot publish a stale revision.
    """
    workspace = store._workspace(seat, write=True)
    now = now or timezone.now()
    schedule = BudgetWatch.objects.filter(workspace=workspace, due__lte=now).first()
    if schedule is None:
        return False
    try:
        with transaction.atomic():
            old = _snapshot(_history(workspace).first())
            _check(seat, schedule, old, old["policy"], old["rows"], "scheduled", now)
    except (ValueError, KeyError, ArithmeticError, OSError):
        # Restore the cursor after rolling back the savepoint. Never expose
        # raw parser exceptions or contract values as operational details.
        schedule.refresh_from_db()
        schedule.failures = min(7, schedule.failures + 1)
        schedule.due = now + timedelta(minutes=min(60, 2 ** (schedule.failures - 1)))
        schedule.save(update_fields=["due", "failures"])
        if schedule.failures == 1:
            ops.audit(seat, "budget.failed")
    return True
