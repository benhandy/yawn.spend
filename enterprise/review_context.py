"""Reopen decisions from the same membership-filtered revisions as the review."""
from datetime import date, timedelta
from fractions import Fraction

from .agent_math import number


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


def correction_review(state):
    """Explain the specific replacement, never a later snapshot or a missing day."""
    change = latest_correction(state)
    if not change:
        return None
    pair = {event["version"]: event for event in state["history"]}
    old = pair[change["before"]]
    new = pair[change["after"]]
    before = dict(old["rows"])
    after = dict(new["rows"])
    if not before.keys() <= after.keys() or any(
            len(row["rows"]) != len(dict(row["rows"])) for row in (old, new)):
        return change
    kind = new["policy"]["kind"]
    places = 2 if kind == "USD" else 6

    def display(value, signed=False):
        # Validated daily rows are already denominated in cents or microcredits.
        units = abs(value) * 10**places
        if units.denominator != 1:
            raise ValueError("Unsupported precision in accepted evidence.")
        whole, remainder = divmod(int(units), 10**places)
        fraction = f".{remainder:0{places}d}" if remainder else ""
        sign = "−" if value < 0 else "+" if signed and value else ""
        return f"{sign}{whole:,}{fraction} {kind}"

    original = sum(Fraction(v) for v in before.values())
    revised = sum(Fraction(after[day]) for day in before)
    total = sum(Fraction(v) for v in after.values())
    extra = len(after) - len(before)
    # A replacement can also switch models. Only quote saved projections
    # with identical coverage and terms. Never reconstruct an old forecast.
    snapshots = [event.get("result", {}) for event in (old, new)]
    if (not extra and old["policy"] == new["policy"]
            and all(r.get("method") and r.get("outlook") for r in snapshots)):
        values = [f"{r['outlook']} ({r['method']})" for r in snapshots]
        if values[0] != values[1]:
            change["projection"] = (
                f"Estimated close at replacement · {values[0]} → {values[1]}. "
                "Same dates. These are projections, not additional charges."
            )
    return change | {"summary": (
        f"Accepted total {display(original)} → {display(total)}. "
        f"Revised days {display(revised-original, True)}. "
        f"New days ({extra}) {display(total-revised, True)}. "
        f"Net change {display(total-original, True)}."
    )}


def _movement(before, after, kind):
    """Explain the net of accepted rows only. Estimates never enter this sum."""
    delta = sum(map(Fraction, after.values())) - sum(map(Fraction, before.values()))
    if not delta:
        return "Recorded total unchanged."
    value = abs(delta)
    direction = "rose" if delta > 0 else "fell"
    if kind == "USD":
        amount = number(value, money=True).removesuffix(".00")
        return f"Recorded spend {direction} ${amount}."
    return f"Recorded usage {direction} by {number(value, 6)} credits."


def _saved_outlooks(event, state, coverage):
    """Display the two saved estimates only with complete coverage at both checks."""
    old, new = event["result"], state["result"]
    if not coverage or not coverage.get("current") or not event.get("at"):
        return ""
    if not all(r.get("outlook") and r.get("method") and r.get("through") for r in (old, new)):
        return ""
    if (old["through"] != event["rows"][-1][0] or new["through"] != state["rows"][-1][0]
            or new["through"] != coverage.get("cutoff")
            or date.fromisoformat(old["through"]) != date.fromisoformat(event["at"][:10]) - timedelta(days=1)):
        return ""
    if old["outlook"] == new["outlook"] and old["method"] == new["method"]:
        return ""
    return f"Estimated close · {old['outlook']} ({old['method']}) → {new['outlook']} ({new['method']})."


def _trend_change(old, new, before, after):
    """Explain a changed fit only when the seven-day alternative is directly comparable."""
    if (old["method"] != "Steady week · v1" or new["method"] != "Trend · v1"
            or len(before) < 8 or list(before) != list(after)
            or not new.get("pace") or not new.get("projected")
            or old.get("pace") != new["pace"] or old.get("projected") != old["outlook"]):
        return ""
    dates = list(before)[-14:]
    revised = [d for d in dates if Fraction(before[d]) != Fraction(after[d])]
    if not revised or any(day in dates[-7:] for day in revised):
        return ""
    return (f"After the correction, the last {len(dates)} days fit a trend. "
            f"The last seven days still average {new['pace']} a day. "
            f"At that pace the estimate went from {old['projected']} to {new['projected']}. "
            "Check whether the change will last.")


def since_decision(state, coverage=None):
    """Compare accepted days to the latest owner note, never to a login or another cycle."""
    if not state.get("note") or not state.get("policy"):
        return None
    for event in state["history"]:
        if event.get("policy") != state["policy"]:
            return None
        if event["action"] == "note":
            if event.get("note") != state["note"]:
                return None
            before = dict(event["rows"])
            after = dict(state["rows"])
            if (not before or not before.keys() <= after.keys()
                    or len(before) != len(event["rows"]) or len(after) != len(state["rows"])):
                return None
            # The last replacement may account for only part of the movement.
            # Preserve every differing day against the note, including explicit zeros.
            changes = [(day, before.get(day), value) for day, value in after.items()
                       if day not in before or Fraction(value) != Fraction(before[day])]
            added = len(after) - len(before)
            changed = len(changes) - added
            summary = (f"Revised days · {changed}. New days · {added}."
                       if changed or added else "No daily totals changed.")
            old, new = event["result"], state["result"]
            if (changed or added) and old.get("used") and new.get("used"):
                summary += f" Recorded · {old['used']} → {new['used']}."
            outlook = _saved_outlooks(event, state, coverage)
            return dict(version=event["version"], summary=summary, changed=changed, added=added,
                        date=event.get("at", "")[:10], outlook=outlook, changes=changes,
                        movement=_movement(before, after, state["policy"]["kind"]) if changed or added else "",
                        previous=old["outlook"] if outlook else "",
                        explanation=_trend_change(old, new, before, after) if outlook else "",
                        switched=bool(outlook and old["method"] != new["method"]))
    return None
