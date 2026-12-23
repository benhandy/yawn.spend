"""Conditional USD scenarios against complete, current observation windows."""
from datetime import date, timedelta
from decimal import Decimal
import re

from .watch_math import evaluate


def compare(policy, rows, today, target):
    """Compare a daily USD target starting today and after seven unchanged days."""
    if not isinstance(target, str) or not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,2})?", target):
        raise ValueError("Enter a daily USD amount with up to two decimal places.")
    result = evaluate(policy, rows, today)
    days = (date.fromisoformat(policy["end"]) - today).days + 1
    if (policy["kind"] != "USD" or result["status"] not in {"watch", "threshold", "projected", "over"}
            or days < 8 or len(rows) < 7 or rows[-1][0] != (today - timedelta(days=1)).isoformat()):
        raise ValueError("Use a current USD cycle with seven complete days through yesterday and eight days left.")
    amounts = [Decimal(value) for _, value in rows]
    # Seven days at the trailing seven-day pace exactly repeat that week's total.
    weekly = sum(amounts[-7:])
    daily = Decimal(target)
    if not 0 < daily * 7 < weekly:
        raise ValueError("Use a positive target below the trailing seven-day average.")
    now = sum(amounts) + daily * days
    later = sum(amounts) + weekly + daily * (days - 7)
    limit = Decimal(policy["limit"])
    return {key: f"${value:,.2f}".removesuffix(".00") for key, value in {
        "now": now, "later": later, "difference": later - now,
        "over": max(0, later - limit), "now_over": max(0, now - limit),
    }.items()}
