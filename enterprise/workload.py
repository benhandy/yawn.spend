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
