"""Read-only comparisons on the same accepted revision as the budget decision."""
from datetime import date
from fractions import Fraction

from .agent_math import number
from .intervention import lead_days
from .watch_math import _usd


def explain(state, coverage):
    policy, result = state["policy"], state["result"]
    rows = state["rows"]
    if not rows or not coverage or policy.get("paused"):
        return {}
    start = date.fromisoformat(policy["start"])
    length = (date.fromisoformat(policy["end"]) - start).days + 1
    count = len(rows)
    if count >= length or coverage.get("cutoff") != rows[-1][0] or result.get("through") != rows[-1][0]:
        return {}
    if coverage["status"] in {"delayed", "stale"}:
        lag = coverage["lag"]
        allowance = lead_days(policy)
        timing = (f"The gap spans at least your {allowance}-day response allowance."
                  if allowance and lag >= allowance else
                  f"The response allowance is {allowance} UTC calendar days.")
        return dict(title="Check the source first",
                    message=f"{lag} closed UTC day{'s' if lag != 1 else ''} missing. {timing} "
                            f"Last confirmed balance through {rows[-1][0]} · {result['remaining']} remaining. "
                            "Current usage is unknown. Check the provider and refresh before comparing forecasts.")
    if coverage["status"] != "current" or result["status"] not in {"projected", "watch", "threshold"}:
        return {}
    if count < 3 or not result.get("outlook_exact"):
        return {}
    used = sum(Fraction(row[1]) for row in rows)
    sheet = used * length / count
    outlook = Fraction(result["outlook_exact"])
    budget = Fraction(policy["limit"])
    gap = abs(outlook - sheet)
    if gap:
        delta = _usd(gap) if policy["kind"] == "USD" else number(gap, 6) + " credits"
        direction = "above" if outlook > sheet else "below"
        title = f"Outlook · {delta} {direction} straight-line pace"
    else:
        title = "Both estimates agree on the close"
    if (outlook > budget) != (sheet > budget):
        higher = "the outlook" if outlook > budget else "straight-line pace"
        decision = f"Only {higher} exceeds the budget. Check whether recent demand will continue."
    elif sheet > budget:
        decision = "Both exceed budget. Check which workloads can move."
    elif budget in (sheet, outlook):
        decision = "At least one estimate uses the entire budget. Check the next complete day."
    else:
        decision = "Both finish below budget. Check again after the next complete day."
    if max(outlook, sheet) <= budget and result.get("projected_risk"):
        decision += " Recent pace still exceeds budget and keeps the warning open."
    if result.get("plan_shortfall"):
        decision = "The spreadsheet excludes scheduled minimums, which already exceed the remaining budget."
    elif result.get("planned"):
        decision += " The spreadsheet excludes all scheduled spending assumptions."
    return dict(title=title, message=decision, sheet=result["cycle_projection"],
                math=f"{result['used']} ÷ {count} complete days × {length} cycle days",
                method=f"{result['method']} · {result['reason']}",
                outlook=result["outlook"],
                assumption="Straight-line pace weights every day equally. Use it as a cross-check if a recent change was temporary. "
                           "Comparisons use unrounded amounts. This check does not change alerts.")
