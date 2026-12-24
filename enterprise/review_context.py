"""Reopen decisions from the same membership-filtered revisions as the review."""
from datetime import date, timedelta
from fractions import Fraction


def adjacent_close(state):
    policy = state["policy"]
    start = date.fromisoformat(policy["start"])
    if start == date.min:
        return None
    previous_end = str(start - timedelta(days=1))
    for event in state["history"]:
        terms = event.get("policy") or {}
        if terms.get("end") == previous_end and all(
                terms.get(key) == policy[key] for key in ("scope", "kind", "synthetic")):
            # Never skip a newer incomplete snapshot to find an older close.
            return event if event["result"]["status"] == "closed" else None
    return None


def latest_correction(state):
    """Compare overlap only. A new day cannot explain a change to an old one."""
    history = state["history"]
    for newer, older in zip(history, history[1:]):
        if not older.get("policy") or not newer.get("policy"):
            break
        if any(newer["policy"][key] != older["policy"][key]
               for key in ("scope", "kind", "synthetic", "start", "end")):
            break
        if newer["action"] != "import":
            continue
        old = dict(older["rows"])
        changes = [(day, old[day], value) for day, value in newer["rows"]
                   if day in old and Fraction(old[day]) != Fraction(value)]
        if changes:
            return dict(before=older["version"], after=newer["version"], changes=changes)
    return None
