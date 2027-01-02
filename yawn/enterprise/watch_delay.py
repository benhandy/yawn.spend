"""Conditional USD scenarios against complete, current observation windows."""
from datetime import date, timedelta
from fractions import Fraction
import re

from .commitments import floors
from .watch_math import _usd, evaluate


def compare(policy, rows, today, target):
    """Compare a daily USD target starting today and after seven unchanged days."""
    if not isinstance(target, str) or not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,2})?", target):
        raise ValueError("Enter a daily USD amount with up to two decimal places.")
    result = evaluate(policy, rows, today)
    days = (date.fromisoformat(policy["end"]) - today).days + 1
    if (policy["kind"] != "USD" or result["status"] not in {"watch", "threshold", "projected", "over"}
            or days < 8 or len(rows) < 7 or rows[-1][0] != (today - timedelta(days=1)).isoformat()):
        raise ValueError("Use a current USD cycle with seven complete days through yesterday and eight days left.")
    amounts = [Fraction(value) for _, value in rows]
    # Seven days at the trailing seven-day pace exactly repeat that week's total.
    weekly = sum(amounts[-7:])
    daily = Fraction(target)
    if not 0 < daily * 7 < weekly:
        raise ValueError("Use a positive target below the trailing seven-day average.")
    minimums = floors(policy, today - timedelta(days=1))
    now = sum(amounts) + sum(max(daily, minimums.get(i, 0)) for i in range(1, days + 1))
    later = now + sum(max(weekly / 7, minimums.get(i, 0)) - max(daily, minimums.get(i, 0))
                      for i in range(1, 8))
    limit = Fraction(policy["limit"])
    return {key: _usd(value) for key, value in {
        "now": now, "later": later, "difference": later - now,
        "over": max(0, later - limit), "now_over": max(0, now - limit),
    }.items()}
