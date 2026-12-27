"""A single dated owner assumption. Never an adjustment to settled usage or alerts."""
from datetime import date, timedelta
from fractions import Fraction
import re
from statistics import median

from . import commitments
from .agent_math import number
from .watch_math import _usd

DAY = timedelta(days=1)
OPEN = {"watch", "threshold", "projected"}


def current(policy, rows, result, today):
    return (not policy.get("paused") and result.get("status") in OPEN
            and not result.get("delayed") and not result.get("exhausted")
            and 3 <= len(rows) and rows[-1][0] == str(today - DAY) == result.get("through")
            and today <= date.fromisoformat(policy["end"]))


def _amount(value, kind):
    places = 2 if kind == "USD" else 6
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,%d})?" % places, value):
        raise ValueError(f"Use an exact positive amount with up to {places} decimal places.")
    return Fraction(value)


def checked(policy, rows, today, item):
    recent = dict(rows[-7:])
    day = item.get("day")
    if day not in recent or day >= str(today):
        raise ValueError("Choose one of the last seven recorded days.")
    stamp = item.get("as_of", "")
    if not day < stamp <= str(today) or date.fromisoformat(stamp).isoformat() != stamp:
        raise ValueError("Check when the work was confirmed.")
    value = _amount(item.get("amount"), policy["kind"])
    recorded = Fraction(recent[day])
    if recorded != Fraction(item["recorded"]) or not 0 < value <= recorded:
        raise ValueError("Use only the part of that day’s total supported by your records.")
    if item.get("basis") not in ("owner", "record"):
        raise ValueError("Check the source of this assumption.")
    if item.get("status") == "recurring":
        run = item.get("next", "")
        if not str(today) <= run <= policy["end"] or date.fromisoformat(run).isoformat() != run:
            raise ValueError("Select the next run from today through the end of this budget.")
    elif item.get("status") != "finished" or item.get("next"):
        raise ValueError("Choose finished with no next date, or provide one expected rerun.")
    return value


def scenario(policy, rows, result, today):
    """Compute a dated sensitivity alongside the original outlook, never in its place."""
    item = policy.get("workload")
    if not item or not current(policy, rows, result, today):
        return {}
    try:
        amount = checked(policy, rows, today, item)
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return {}
    recent = rows[-7:]
    values = [Fraction(v) for _, v in recent]
    values[[d for d, _ in recent].index(item["day"])] -= amount
    # A new large day may be unrelated or billed late. Ask for a fresh review
    # instead of classifying the extra charges as another run.
    typical = median(values)
    if any(d > item["day"] and Fraction(v) >= typical + amount
           for d, v in recent):
        return {}
    pace = sum(values) / len(values)
    used = sum(Fraction(v) for _, v in rows)
    end = date.fromisoformat(policy["end"])
    floors = commitments.floors(policy, today - DAY)
    rerun = item.get("next")
    remaining = (end - today).days + 1
    limit = Fraction(policy["limit"])
    running = used
    crossing = ""
    lift = Fraction()
    for i in range(remaining):
        when = str(today + DAY*i)
        base = pace + (amount if when == rerun else 0)
        extra = max(0, floors.get(i+1, 0) - base)
        lift += extra
        running += base + extra
        if running > limit and not crossing:
            crossing = when

    def show(value):
        return _usd(value) if policy["kind"] == "USD" else number(value, 6) + " credits"

    delta = running - limit
    impact = f"{show(abs(delta))} {'over' if delta > 0 else 'left'}" if delta else "exactly on budget"
    expires = min(end + DAY, date.fromisoformat(item["day"]) + 8*DAY)
    if rerun:
        expires = min(expires, date.fromisoformat(rerun)+DAY)
    return dict(exact=str(running), close=show(running), impact=impact, crossing=crossing,
                pace=show(pace), pace_exact=str(pace), days=remaining, window=len(values),
                portion=show(amount), floor_lift=show(lift), expires=str(expires),
                outlook=result["outlook"], through=result["through"])


def native_choices(report, rows):
    """Only accepted, cent-exact lines. Coordinates identify charges, never jobs."""
    if not report:
        return []
    days = dict(rows[-7:])
    choices = []
    for line in report["lines"]:
        day = line["start"][:10]
        value = Fraction(line["amount"])
        if day in days and value > 0 and (value * 100).denominator == 1:
            cents = int(value * 100)
            choices.append(dict(day=day, line=str(line["number"]), ref=line["ref"],
                                amount=f"{cents//100}.{cents%100:02d}"))
    return choices


def _source(state):
    if state.get("native"):
        return "native:" + state["native"]
    if state["policy"].get("synthetic"):
        return "simulated"
    if state.get("provenance"):
        origin = state["provenance"]
        return f"feed:{origin['kind']}:{origin['source']}"
    return "manual"


def capture(state, payload, today, report=None):
    policy, rows = state["policy"], state["rows"]
    if not current(policy, rows, state["result"], today):
        raise ValueError("Refresh the complete days before comparing workloads.")
    if payload.get("confirm") is not True:
        raise ValueError("Check your workload records before confirming this share.")
    if bool(state.get("work")) != payload.get("replace", False):
        raise ValueError("Confirm replacement. Only one workload assumption can be active.")
    label = payload.get("reference")
    if not isinstance(label, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ./_-]{0,59}", label):
        raise ValueError("Use a short fictional batch reference without secrets.")
    item = dict(status=payload.get("status"), reference=label, as_of=str(today),
                next=payload.get("next", ""), basis="owner", source=_source(state), revision=state["version"])
    if state.get("native"):
        if not report or report["digest"] != state["native"] or report["rows"] != rows:
            raise ValueError("Reopen the accepted cost export.")
        source = next((c for c in native_choices(report, rows) if c["line"] == payload.get("line")), None)
        if not source:
            raise ValueError("Select one complete, cent-exact usage line.")
        item.update(source, digest=report["digest"], basis="record")
    else:
        item.update(day=payload.get("day"), amount=payload.get("amount"))
    item["recorded"] = dict(rows).get(item["day"])
    checked(policy, rows, today, item)
    return item


def update(state, item, today, corrected=False):
    """Hold permanently on conflicts. Only an explicit replacement can reactivate."""
    state["work"] = item
    state.pop("what_if", None)
    policy, rows, result = state["policy"], state["rows"], state["result"]
    if item.get("hold"):
        return
    if corrected or item.get("source") != _source(state):
        reason = "The source changed. Check the charge again."
    elif item["day"] not in dict(rows[-7:]):
        reason = "This charge has left the recent pace. The comparison ended."
    elif item["next"] and rows[-1][0] >= item["next"]:
        reason = "The expected date is recorded. Check whether the work ran."
    elif not current(policy, rows, result, today):
        return
    else:
        estimate = scenario(policy | dict(workload=item), rows, result, today)
        if estimate:
            state["what_if"] = estimate
            return
        reason = "Check later charges. A large day could be new work or delayed billing."
    state["work"] = item | dict(hold=reason)
