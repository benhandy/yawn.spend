"""Compare future credit intensity without changing the reported log or the saved plan."""
from fractions import Fraction

from forecast import amount
from .agent_math import exact, number


def stress(inputs, estimates):
    """Attach a separate 25% increase in credits per completed task at each volume."""
    used = amount(inputs["used"], "Usage")
    limit = amount(inputs["allowance"], "Allowance")
    price = amount(inputs["price"], "Overage price") if inputs["price"] else None
    multiplier = Fraction(5, 4)
    unit = used * multiplier / int(inputs["completed"])
    capacity = max(0, limit - used) // unit
    feasible = []
    for stop, estimate in estimates.items():
        # exact_total is a rational string. Never calculate from rounded display cells.
        future = Fraction(estimate["exact_total"]) - used
        closing = used + future * multiplier
        if closing <= limit:
            feasible.append(int(stop))
        excess = max(0, closing - limit)
        estimate.update(
            stress_balance=exact(abs(closing - limit)),
            stress_direction="over" if excess else "left",
            stress_total=exact(closing),
            stress_cost=number(excess * price, money=True) if price is not None else None,
        )
    return {
        "unit": exact(unit), "capacity": number(capacity),
        "highest": str(max(feasible)) if feasible else None,
    }
