"""Offline conditional projections for validated fresh daily cents only."""
from fractions import Fraction

NAMES = ("pace_guard", "level_shift", "trend_guard")


def _mean(values):
    return Fraction(sum(values), len(values))


def _rate(name, cents, remaining):
    """Estimate only future daily spend. Never clip the accepted total."""
    high, runner_up = sorted(cents, reverse=True)[:2]
    # Cap one exceptional observation for rate estimation alone.
    excess = max(0, high - 2 * runner_up)
    cycle = Fraction(sum(cents) - excess, len(cents))
    if name == "pace_guard" or len(cents) < 5:
        return cycle
    if excess:
        cents = tuple(v if v != high else high - excess for v in cents)
    recent = _mean(cents[-7:])
    base = (2 * recent + cycle) / 3

    # Two days in a new range can indicate a change in workload.
    earlier, latest = cents[-9:-2], cents[-2:]
    old = _mean(earlier)
    if min(latest) > max(earlier) and min(latest) * 4 > 5 * old:
        return _mean(latest)
    if max(latest) < min(earlier) and max(latest) * 2 < old:
        return _mean(latest)
    prior = _mean(cents[:-3])
    if min(cents[-3:]) > 2 * prior or max(cents[-3:]) * 2 < prior:
        return _mean(cents[-3:])
    if name == "trend_guard" and len(cents) >= 8:
        window = min(7, len(cents) // 2)
        previous = cents[-2 * window:-window]
        current = cents[-window:]
        before, now = _mean(previous), _mean(current)
        if (not excess and now * 5 > 6 * before
                and min(current) * 2 > now and min(previous) * 2 > before):
            # Increase the rate by at most one more block's change.
            return now + (now - before) * min(remaining, window) / window
    return base


def _request(cents, length, budget, lead, rate, close):
    """Require persistence, urgency or a material margin."""
    n = len(cents)
    used = sum(cents)
    prior_pressure = sum(cents[:-1]) * length > budget * (n - 1)
    urgent = used + (lead + 1) * rate > budget
    margin = 110 if n < 7 else 105
    if used * length < budget * n:
        margin = 125
    return close > budget and (prior_pressure or urgent or close * 100 >= margin * budget)


def predict(name, cents, length, budget, lead):
    """Return exact conditional close and a projection-only request to investigate.

    The caller handles freshness, actual thresholds and confirmed breaches.
    Lead is an allowance in calendar days, never a simulated event time.
    """
    if name not in NAMES:
        raise ValueError("Unknown candidate")
    if (type(length) is not int or length < 1 or type(budget) is not int or budget < 1
            or type(lead) is not int or lead < 0 or any(type(x) is not int or x < 0 for x in cents)):
        raise ValueError("Expected complete nonnegative daily cents, positive budget and integer days")
    n = len(cents)
    if n < 3 or n >= length:
        return None, False
    used = sum(cents)
    left = length - n
    rate = _rate(name, cents, left)
    close = used + left * rate
    return close, _request(cents, length, budget, lead, rate, close)
