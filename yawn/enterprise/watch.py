"""One monitored contract per workspace. All timestamps and day cutoffs are UTC."""
from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone

from pilot import store
from . import commitments, freshness, issued, ops, watch_math, workload
from .models import BudgetWatch, BudgetEvent, Membership, UsageSource

from .watch_priority import transition as _transition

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
def read(seat, *, history_limit=30, include_issued=False):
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
    if include_issued and state["policy"]:
        state = dict(state, issued=issued.review(_history(workspace), state, owner))
    return dict(state, history=history,
                checked=schedule.checked.isoformat() if schedule and schedule.checked else "",
                due=schedule.due.isoformat() if schedule and schedule.due else "",
                error=RETRY if schedule and schedule.failures else "")


def _record(seat, action, now, snapshot):
    from . import notifications
    event = BudgetEvent.objects.create(workspace_id=seat.workspace_id, action=action, at=now, snapshot=snapshot)
    notifications.issue(seat, event)
    ops.audit(seat, "budget." + action)
    if snapshot["notice"]:
        ops.audit(seat, "budget.notice")


def _check(seat, schedule, old, policy, rows, action, now, corrected=False, provenance=None, native=None, file_digest=None):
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
    if changed or native:
        state = _transition(old, policy, result, corrected)
        state.update(policy=policy, rows=rows, result=result, note=old["note"], archived=False,
                     decision=old.get("decision", ""), followup=old.get("followup", ""),
                     original=old.get("original") or (
                         {"at": now.date().isoformat(), "value": result["projected"],
                          "outlook": result["outlook"], "outlook_exact": result["outlook_exact"],
                          "method": result["method"], "limit": policy["limit"]}
                         if result.get("projected") else {}))
        if native:
            state["native"] = native["digest"]
            state["cost_report"] = native
        elif old.get("native"):
            state["native"] = old["native"]
        if action != "import":
            provenance = old.get("provenance")
            state["manual_accepted"] = old.get("manual_accepted", "")
        else:
            state["manual_accepted"] = "" if provenance else now.isoformat()
        if action != "import":
            file_digest = old.get("file_digest")
        if file_digest:
            state["file_digest"] = file_digest
        if provenance:
            state["provenance"] = provenance
        if old.get("work"):
            workload.update(state, old["work"], now.date(), corrected)
        _record(seat, action, now, state)
    elif action == "run":
        ops.audit(seat, "budget.unchanged")
    schedule.checked = now
    schedule.due = None if policy["paused"] or result["status"] == "closed" else freshness.next_check(policy, now)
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
    native = None
    if action == "save":
        if policy and any(policy.get(k, False) != payload.get(k, False) for k in IDENTITY):
            raise ValueError("Archive this cycle before changing its dates, source, unit or scope.")
        if payload.get("interval") not in INTERVALS:
            raise ValueError("Select a monitoring interval.")
        if "plans" in payload:
            raise ValueError("Change scheduled spending separately.")
        previous = policy.get("plans")
        due = None
        if payload.get("export_time"):
            due = UsageSource.objects.filter(workspace=workspace, failures=0).values_list("due", flat=True).first()
        policy = freshness.with_export_time(dict(payload, paused=policy.get("paused", False)), now, policy, due)
        if previous:
            policy["plans"] = previous
    elif action in ("plan", "unplan"):
        if policy["paused"] or ops.paused():
            raise ValueError("Resume monitoring before changing scheduled spending.")
        policy = commitments.change(policy, payload, now.date(), action == "unplan")
    elif action == "import":
        if policy.get("synthetic") or policy["paused"] or ops.paused():
            raise ValueError("Manual imports are unavailable for a simulated feed or paused monitor.")
        if not provenance and UsageSource.objects.filter(workspace=workspace).exists():
            raise ValueError("Disconnect the scheduled source before importing manually.")
        native = payload.get("cost_report")
        if old.get("native") and not native:
            raise ValueError("Keep the original cost format for this cycle.")
        if native and (payload["rows"] != native["rows"] or policy["kind"] != "USD"
                       or (policy["scope"], policy["start"], policy["end"]) !=
                       (native["label"], native["start"], native["end"])):
            raise ValueError("The cost export must match the monitored account, service and month.")
        rows = payload["rows"]
        if not rows or len(rows) < len(old["rows"]):
            raise ValueError("Include all previously accepted dates in this snapshot.")
        corrected = old["rows"] != rows[:len(old["rows"])]
        if corrected and payload.get("corrected") is not True:
            raise ValueError("Prior usage changed. Check the source and confirm the correction.")
    elif action in ("workload", "withdraw"):
        # An annotation cannot advance checks, reopen or acknowledge a warning,
        # or change the marks against which the next escalation is measured.
        state = dict(event.snapshot, notice="", delivery="")
        if action == "withdraw":
            if not state.pop("work", None) or payload.get("confirm") is not True:
                raise ValueError("Confirm removal of this workload assumption.")
            state.pop("what_if", None)
        else:
            from . import ingest
            source = ingest.read(seat, now=now)
            live = read(seat, history_limit=1)
            if (ops.paused() or source["warning"] or not freshness.describe(live, source, now)["current"]
                    or not schedule.checked or schedule.checked.date() != now.date()):
                raise ValueError("Refresh the source and monitoring check before comparing workloads.")
            report = None
            if old.get("native"):
                from .native_review import prior_report
                report = prior_report(workspace)
            item = workload.capture(old, payload, now.date(), report)
            workload.update(state, item, now.date())
        _record(seat, action, now, state)
        return read(seat)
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
            # Missing fields preserve the last decision. A deliberately blank
            # date clears it. Retaining a past reminder must not postpone it.
            followup = payload.get("followup", old.get("followup", ""))
            if followup:
                try:
                    day = date.fromisoformat(followup)
                except (ValueError, TypeError):
                    raise ValueError("Choose a valid follow-up date.") from None
                if day.isoformat() != followup or (day < now.date() and followup != old.get("followup")):
                    raise ValueError("Choose today or a later UTC date for the follow-up.")
            decision = payload.get("decision", old.get("decision") or "investigate")
            if decision not in ("investigate", "plan", "reported", "reviewed"):
                raise ValueError("Choose a review stage.")
            # A cleared hold later cannot make the original outlook current.
            from . import ingest
            coverage = freshness.describe(read(seat, history_limit=1), ingest.read(seat, now=now), now)
            state.update(note=note, followup=followup, decision=decision,
                         note_coverage=coverage["status"])
        _record(seat, action, now, state)
        return read(seat)
    elif action != "run":
        raise ValueError("Choose a monitoring action.")
    if action in ("pause", "resume", "save"):
        UsageSource.objects.filter(workspace=workspace, paused=False).update(
            due=None if policy["paused"] else now)
    _check(seat, schedule, old, policy, rows, action, now, corrected, provenance, native, payload.get("file_digest") if action == "import" else None)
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
