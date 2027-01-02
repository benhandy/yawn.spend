"""Describe accepted UTC coverage separately from local polling and evaluation."""
from datetime import date, datetime, timedelta, timezone
import re


def utc(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if value.utcoffset() is None:
        raise ValueError("Use a timestamp with a UTC offset.")
    return value.astimezone(timezone.utc)


def describe(state, source, now):
    """Read only accepted rows, never pending observations or file modification times."""
    now = utc(now)
    today = now.date()
    policy = state.get("policy") or {}
    rows = state.get("rows") or []
    provenance = state.get("provenance") or {}
    cutoff = rows[-1][0] if rows else ""
    end = date.fromisoformat(policy["end"]) if policy else today
    start = date.fromisoformat(policy["start"]) if policy else today
    expected = min(today - timedelta(days=1), end)
    last = date.fromisoformat(cutoff) if cutoff else None
    lag = max(0, (expected - last).days if last else (expected - start).days + 1)
    times = dict(checked=source.get("checked"), success=source.get("success"),
                 evaluated=state.get("checked"), accepted=provenance.get("accepted") or state.get("manual_accepted"))
    stamps = {k: utc(v) for k, v in times.items() if v}
    coverage = f"Through {cutoff} UTC." if cutoff else "No accepted days."
    if lag:
        coverage += f" {lag} closed {'day is' if lag == 1 else 'days are'} missing."
    elif last and last < end:
        coverage += " Today is incomplete and excluded."

    def describe_as(status, label, action):
        return dict(status=status, label=label, detail=coverage, action=action, cutoff=cutoff,
                    lag=lag, current=status == "current", publication=None,
                    corrected=bool(provenance.get("corrected")),
                    **{k: stamps[k].isoformat() if k in stamps else "" for k in times})

    if not policy:
        return describe_as("empty", "No active budget", "Set up a budget to check daily coverage.")
    if (last and last >= today) or any(stamp > now for stamp in stamps.values()):
        return describe_as("clock", "Check the clock", "Verify UTC dates before using this result.")
    if policy.get("paused") or source.get("paused") or source.get("operator_paused"):
        return describe_as("paused", "Monitoring paused", "Resume checks before relying on this result.")
    if any(v and now > utc(v) + timedelta(minutes=1) for v in (state.get("due"), source.get("due"))):
        return describe_as("overdue", "Check overdue", "Check the worker and refresh the evidence.")
    if state.get("error") or source.get("status") == "retry":
        return describe_as("retry", "Last check failed", "Check local access and verify the next retry.")
    if source.get("status") == "review":
        label = "Correction awaiting review" if source.get("corrected") else "New days awaiting review"
        return describe_as("review", label, "Ask the owner to check the pending snapshot.")
    if source.get("status") == "held":
        return describe_as("held", "Replacement held", "Check the file and publish a complete replacement.")
    if source.get("status") == "waiting" or not last:
        if expected < start:
            return describe_as("waiting", "No closed days yet", "Wait for the first UTC day to end.")
        return describe_as("waiting", "Waiting for evidence", f"Provide complete UTC days from {start}.")
    if last == end:
        return describe_as("closed", "Cycle covered", "Reconcile the final statement and check for corrections.")
    if today > end or lag > policy["freshness"]:
        return describe_as("stale", "Evidence overdue", f"Refresh from {last + timedelta(days=1)}. Never assume zero.")
    if lag:
        return describe_as("delayed", "Within tolerance, still behind", "Refresh to yesterday before changing pace.")
    return describe_as("current", "Through yesterday", "Check the next complete UTC day.")


def file_exceptions(history):
    """Group consecutive failed reads until a match or acceptance, within retained history."""
    episodes = []
    current = None
    for event in reversed(history):
        status = event["status"]
        if status in {"retry", "held", "review"}:
            if current is None:
                current = {"first_seen": event["at"]}
                episodes.append(current)
            current.update(detail=event["detail"], status=status)
        elif current and status in {"accepted", "duplicate"}:
            current.update(resolved=event["at"], through=event["through"], revision=event["revision"])
            current = None
    return episodes[::-1]


def _next_slot(now, slot):
    hour, minute = map(int, slot.split(":"))
    at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return at if at > now else at + timedelta(days=1)


def next_check(policy, now):
    """An early import must not bring tomorrow's missing-data check forward."""
    if policy.get("export_time"):
        return _next_slot(utc(now), policy["regular_read"])
    return now + timedelta(minutes=policy["interval"])


def next_read(policy, now, through):
    """Bound local read latency after UTC rollover. Never assume a file exists."""
    now = utc(now)
    usual = next_check(policy, now)
    if policy.get("export_time"):
        extra = _next_slot(now, policy["export_time"])
        end = date.fromisoformat(policy["end"])
        missing = not through or (extra.date() - date.fromisoformat(through)).days > 1
        if (missing and through != policy["end"] and policy["start"] < str(extra.date())
                and (extra.date() - end).days <= 7):
            return min(usual, extra)
        return usual
    if policy.get("catch_up") is not True or policy["interval"] <= 15:
        return usual
    start, end = (date.fromisoformat(policy[key]) for key in ("start", "end"))
    # Limit accelerated reads to the cycle and its seven-day close window.
    if through == policy["end"] or (now.date() - end).days > 7:
        return usual
    missing = ((now.date() - date.fromisoformat(through)).days > 1 if through
               else now.date() > start)
    if missing:
        return now + timedelta(minutes=15)
    # Start looking for the next complete day at midnight, even on a daily timer.
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    return min(usual, midnight) if now.date() >= start else usual


def with_export_time(policy, now, previous, due=None):
    """Anchor an extra daily file read without shifting the ordinary check."""
    policy = dict(policy)
    policy.pop("regular_read", None)
    slot = policy.get("export_time")
    if not slot:
        policy.pop("export_time", None)
        return policy
    if (not isinstance(slot, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", slot)
            or policy["interval"] != 1440 or policy.get("catch_up") or policy.get("synthetic")):
        raise ValueError("Set a UTC file time only for a daily local export without catch-up.")
    if due and previous.get("interval") == 1440 and not previous.get("catch_up"):
        now = due
    policy["regular_read"] = previous.get("regular_read") or utc(now).strftime("%H:%M")
    return policy
