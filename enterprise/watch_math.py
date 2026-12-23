"""Single-scope UTC monitoring from complete observations. No I/O or wall clock."""
from datetime import date
from fractions import Fraction
from itertools import accumulate
import re

from forecast import DAY, Plan, amount, iso_day, scenarios
from planner import deadline, safe_target

from .agent_math import number


def scenario(stage):
    """Fixed review cutoffs. Never expose subsequent observations to a forecast."""
    if type(stage) is not int or stage not in range(4):
        raise ValueError("Choose one of the four monitoring dates.")
    policy = dict(start="2026-04-01", end="2026-04-30", kind="USD", limit="180000",
                  rate="", threshold=95, freshness=0, scope="Northstar / production", paused=False)
    amounts = ["4500"] * 7 + ["8000"] * 7 + ["5000"] * 16
    count = (7, 14, 21, 30)[stage]
    rows = [[f"2026-04-{i:02d}", total] for i, total in enumerate(amounts[:count], 1)]
    return policy, rows, date(2026, 4, 1) + DAY * count


def _decimal(value, places, label):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,%d})?" % places, value):
        raise ValueError(f"{label} needs up to 12 digits and at most {places} decimal places.")
    return amount(value, label)


def _inputs(policy, rows, today):
    if (not isinstance(policy, dict) or type(today) is not date
            or not isinstance(policy.get("scope"), str) or not policy["scope"].strip()
            or policy.get("kind") not in ("USD", "credits")
            or type(policy.get("paused", False)) is not bool):
        raise ValueError("Choose one named USD budget or credit pool and a UTC evaluation date.")
    start, end = iso_day(policy.get("start")), iso_day(policy.get("end"))
    if not 0 <= (end - start).days <= 365:
        raise ValueError("Use one inclusive cycle of 1 to 366 days.")
    for name, low, high in (("threshold", 1, 100), ("freshness", 0, 366)):
        if type(policy.get(name)) is not int or not low <= policy[name] <= high:
            raise ValueError(f"Choose a {name} between {low} and {high}.")
    money = policy["kind"] == "USD"
    places = 2 if money else 6
    limit = _decimal(policy.get("limit"), places, "Budget")
    if not limit:
        raise ValueError("Use a positive budget.")
    price = policy.get("rate", "")
    if money and price != "":
        raise ValueError("Only a credit allowance can have a conversion rate.")
    rate = Fraction(1) if money else _decimal(price, 9, "USD rate") if price != "" else None
    values = []
    if not isinstance(rows, (list, tuple)) or len(rows) > (end-start).days + 1:
        raise ValueError("Provide at most one observation per cycle day.")
    for i, row in enumerate(rows):
        day = start + i * DAY
        if not isinstance(row, (tuple, list)) or len(row) != 2 or row[0] != day.isoformat():
            raise ValueError(f"Expected {day}. Check for gaps, repeated dates or out-of-order entries.")
        if day >= today:
            raise ValueError(f"Use fully closed UTC days only. {day} is incomplete.")
        values.append(_decimal(row[1], places, f"Usage on {day}"))
    return Plan(start, end, limit, rate or Fraction(), 7), values, rate


def _usd(value):
    if value > 0 and not round(value * 100):
        return "<$0.01"
    return "$" + number(value, money=True).removesuffix(".00")
