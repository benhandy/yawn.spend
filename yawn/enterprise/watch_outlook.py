"""Deterministic daily conditional paths. All inputs and outputs use exact fractions."""
from fractions import Fraction
from itertools import accumulate
from statistics import median

from forecast import DAY


def _average(values):
    return sum(values, Fraction()) / len(values)


def _continuation(values, left):
    """Prefer visible structure. Require repetition before extending a shape."""
    week = values[-7:]
    n = len(values)
    if n >= 14:
        prior = values[-14:-7]
        displacement = sum(abs(a-b) for a, b in zip(prior, week))
        average = _average(week)
        variation = sum(abs(v - average) for v in week)
        if variation and displacement*4 <= variation:
            return ("Weekly pattern", "Two similar weeks. Repeat their same-weekday averages.",
                    [(week[i % 7] + prior[i % 7])/2 for i in range(left)])

    if n >= 7:
        # A repeated exact second difference is strong evidence of a mechanical
        # schedule, but even a perfect fit does not justify unlimited growth.
        changes = [b-a for a, b in zip(week, week[1:])]
        deltas = [b-a for a, b in zip(changes, changes[1:])]
        future = [min(t, 28) for t in range(1, left+1)]
        if min(changes) > 0 and min(deltas) > 0 and len(set(deltas)) == 1:
            return ("Acceleration", "Daily increases grew by the same amount all week. "
                    "Continue that pattern for up to 28 days, then hold the daily amount flat.",
                    [week[-1] + t*changes[-1] + deltas[-1]*t*(t+1)/2 for t in future])

        sample = values[-14:]
        length = len(sample)
        slope = median((b-a)/(j-i) for i, a in enumerate(sample)
                       for j, b in enumerate(sample) if j > i)
        level = median(v + slope*(length-1-i) for i, v in enumerate(sample))
        residuals = [abs(v - level + slope*(length-1-i)) for i, v in enumerate(sample)]
        if (slope and level >= 0 and abs(slope)*(length-1) >= 6*_average(residuals)
                and max(residuals) <= abs(slope)*(length-1)/2):
            return ("Trend", f"Fit a line to {length} days. A one-time step can look like a trend. "
                    "Extend the median daily "
                    "change between pairs for up to 28 days, then hold flat. Stop declines at zero.",
                    [max(Fraction(), level + slope*t) for t in future])

        recent, earlier = week[-3:], values[-10:-3]
        center = _average(recent)
        if (max(recent)-min(recent) <= center/5
                and (min(recent) > max(earlier) or max(recent) < min(earlier))):
            return ("New level", "Three similar days outside the prior range. "
                    "Hold their daily average flat.", [center]*left)

        typical = median(values[-14:])
        if (typical and max(week) > 2*typical and abs(week[-1]-typical) <= typical/5
                and sum(abs(v-typical) <= typical/5 for v in week) >= 4):
            return ("After a spike", f"Usage returned near the {length}-day median. "
                    "Use that median if the burst ends.", [typical]*left)

    if n < 7:
        return ("Short history", f"Only {n} complete days. Hold their average flat. "
                "A full week could change the picture.", [_average(week)]*left)
    if len(set(week)) == 1:
        return ("Steady week", "All seven daily totals match. Repeat that daily amount.", [week[-1]]*left)
    return ("Recent average", "No clear repeating pattern. Hold the last seven days’ average flat.",
            [_average(week)]*left)


def _choices(values, left):
    yield _continuation(values, left)
    week = _average(values[-7:])
    yield "Recent pace", "Repeat the daily average of up to seven recent days.", [week]*left
    yield "Cycle pace", "Repeat the daily average since the start of the cycle.", [_average(values)]*left
    if len(values) >= 10:
        previous = _average(values[-10:-3])
        yield "Earlier pace", "Resume the average of up to seven days before the last three.", [previous]*left
    yield "10% lower", "Use 10% less each day than the recent average.", [week*9/10]*left
    yield "10% higher", "Use 10% more each day than the recent average.", [week*11/10]*left


def alternatives(values, left, floors=None):
    """Distinct paths only. Preserve selection order and the primary explanation."""
    seen = set()
    for name, assumption, daily in _choices(values, left):
        if not seen and floors:
            planned = tuple(max(v, floors.get(i, 0)) for i, v in enumerate(daily, 1))
            if planned != tuple(daily):
                seen.add(planned)
                yield ("Scheduled · " + name,
                       assumption + " Use the higher of each planned daily minimum and that day's estimate.",
                       list(accumulate(planned, initial=sum(values)))[1:])
        key = tuple(daily)
        if key not in seen:
            seen.add(key)
            yield name, assumption, list(accumulate(daily, initial=sum(values)))[1:]


def outlook(values, left, through, limit, show, lag, floors=None):
    rows = []
    within = sum(values) <= limit
    for name, assumption, totals in alternatives(values, left, floors):
        crossing = next((str(through + i*DAY) for i, v in enumerate(totals, 1)
                         if within and v > limit), "")
        rows.append(dict(name=name, assumption=assumption, total=show(totals[-1]),
                         exact=str(totals[-1]), crossing=crossing,
                         path=list(map(str, totals)) if left <= 60 else []))
    first = rows[0]
    total = Fraction(first["exact"])
    closes = [Fraction(row["exact"]) for row in rows]
    crossings = [row["crossing"] for row in rows if row["crossing"]]
    return dict(outlook=first["total"], outlook_exact=first["exact"],
                outlook_risk=bool(first["crossing"]), outlook_crossing=first["crossing"],
                outlook_band=total*10//limit, outlook_excess=show(max(0, total-limit)),
                outlook_headroom=show(max(0, limit-total)), method=first["name"] + " · v1",
                reason=first["assumption"] + (f" Includes {lag} unobserved past days." if lag else ""),
                lower=show(min(closes)), upper=show(max(closes)), scenarios=rows,
                earliest=min(crossings, default=""), latest=max(crossings, default=""),
                adverse_risk=any(row["crossing"] for row in rows[1:]))
