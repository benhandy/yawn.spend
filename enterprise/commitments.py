"""Owner-confirmed daily minimums for one monitored scope. No settlement inference."""
from datetime import date
from fractions import Fraction
import re


def checked(policy):
    plans = policy.get("plans", {})
    if not isinstance(plans, dict) or len(plans) > 366:
        raise ValueError("Use one planned minimum per UTC date.")
    for day, item in plans.items():
        try:
            valid = date.fromisoformat(day).isoformat() == day and policy["start"] <= day <= policy["end"]
        except (TypeError, ValueError):
            valid = False
        if not valid:
            raise ValueError("Choose a UTC date in this budget cycle.")
        if not isinstance(item, dict) or item.get("type") not in ("Workload", "Commitment"):
            raise ValueError("Choose a scheduled workload or spending commitment.")
        value = item.get("amount")
        digits = 2 if policy["kind"] == "USD" else 6
        if (not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,%d})?" % digits, value)
                or Fraction(value) <= 0):
            raise ValueError(f"Use a positive daily amount with up to {digits} decimal places.")
        note = item.get("label")
        if not isinstance(note, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ./_-]{0,59}", note):
            raise ValueError("Use a short fictional reference starting with a letter or number.")
    return plans


def change(policy, payload, today, remove):
    day = payload.get("day", "")
    plans = checked(policy).copy()
    if not isinstance(day, str) or day <= str(today):
        raise ValueError("Choose a future UTC day. Past plans remain in the record.")
    if remove:
        if day not in plans or payload.get("confirm") is not True:
            raise ValueError("Confirm removal of an existing plan.")
        del plans[day]
    else:
        if payload.get("confirm") is not True:
            raise ValueError("Confirm the total minimum for this scope and date.")
        if (day in plans) != payload.get("replace", False):
            raise ValueError("Check the existing date and confirm replacement instead of adding twice.")
        plans[day] = {key: payload.get(key) for key in ("type", "amount", "label")}
    updated = policy | dict(plans=dict(sorted(plans.items())))
    checked(updated)
    return updated


def floors(policy, through):
    """Index by future forecast step. No value for any already recorded day."""
    return {(date.fromisoformat(day) - through).days: Fraction(item["amount"])
            for day, item in checked(policy).items() if day > str(through)}


def daily_target(balance, days, minimums):
    """Largest common cap for unscheduled use with each larger floor reserved once."""
    for minimum in sorted(minimums.values(), reverse=True):
        if minimum * days <= balance:
            break
        balance -= minimum
        days -= 1
    if balance < 0:
        return None
    return balance / days if days else Fraction()
