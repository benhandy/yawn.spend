"""Explain an accepted snapshot without changing alert state or fitting new parameters."""
from fractions import Fraction

from .agent_math import number
from .watch_math import _usd
from .watch_outlook import alternatives


def _amount(value, kind):
    if kind == "USD":
        return _usd(value)
    if 0 < value < Fraction(1, 10**6):
        return "<0.000001 credits"
    return number(value, 6) + " credits"


def replay(rows):
    """At most seven past cutoffs. Each prediction sees only its earlier prefix."""
    values = [Fraction(value) for _, value in rows]
    for i in range(max(3, len(rows) - 7), len(rows)):
        prefix = values[:i]
        method, _, totals = next(alternatives(prefix, 1))
        predicted = totals[0] - sum(prefix)
        yield rows[i][0], method, predicted, values[i], abs(values[i] - predicted)


def describe(state, coverage):
    policy, rows, result = state["policy"], state["rows"], state["result"]
    if (not coverage or coverage.get("status") != "current" or policy.get("paused")
            or result["status"] not in {"watch", "threshold", "projected"}
            or len(rows) < 3 or rows[-1][0] != coverage.get("cutoff")
            or rows[-1][0] != result.get("through") or not result.get("scenarios")):
        return {}

    limit = Fraction(policy["limit"])
    primary = Fraction(result["outlook_exact"])
    recent = Fraction(result["projected_exact"])
    paths = result["scenarios"]
    high = max(paths, key=lambda row: Fraction(row["exact"]))
    low = min(paths, key=lambda row: Fraction(row["exact"]))
    if result.get("plan_shortfall"):
        title = "Scheduled minimums do not fit"
        detail = "Even with no other spending, the planned amounts exceed the balance. Verify the schedule."
    elif result.get("plan_risk") and recent <= limit:
        title = "Scheduled spending changes the decision"
        detail = "Usage alone fits. Check the charge dates before committing more work."
    elif (primary > limit) != (recent > limit):
        title = "Estimates disagree"
        higher = "the selected outlook" if primary > limit else "recent pace"
        lower = "recent pace" if primary > limit else "the selected outlook"
        detail = f"Only {higher} exceeds budget. At {lower}, spending fits. Check whether the change will persist."
    elif primary > limit:
        title = "Outlook and recent pace exceed budget"
        detail = "Check upcoming workloads and approval times with the owner."
        if Fraction(low["exact"]) <= limit:
            detail += f" The {low['name'].lower()} scenario fits at {low['total']}."
    elif Fraction(high["exact"]) > limit:
        title = "No margin in at least one estimate" if max(primary, recent) == limit else "Budget sensitive to demand"
        detail = (f"The outlook and recent pace fit. The {high['name'].lower()} scenario reaches "
                  f"{high['total']}. Check upcoming demand. This scenario does not trigger alerts.")
    elif max(primary, recent) == limit:
        title = "No margin in at least one estimate"
        detail = "Neither estimate exceeds budget. Recheck any additional scheduled work."
    else:
        title = "All tested paths fit"
        detail = "Check planned work outside the recorded pattern. Actual spending can still exceed budget."

    def show(value):
        return _amount(value, policy["kind"])

    sample = list(replay(rows))
    if sample:
        mean = sum(row[-1] for row in sample) / len(sample)
        error = f"Average absolute miss · {show(mean)} over {len(sample)} next-day check{'s' if len(sample) != 1 else ''}."
    else:
        error = "The fourth complete day enables the first next-day check."
    basis = f"{len(rows)} complete UTC days."
    if len(rows) < 7:
        basis += " Less than one week of evidence."
    if result.get("planned"):
        basis += f" The outlook uses daily minimums. Recent pace uses charges alone. Gap · {show(abs(primary - recent))}."
    elif primary == recent:
        # alternatives emits recent pace second unless it exactly duplicates the selected path.
        if any(row["name"] == "Recent pace" for row in paths):
            basis += " Outlook and recent pace reach the same total on different paths."
        else:
            basis += " Outlook and recent pace are the same projection."
    else:
        basis += f" Outlook and recent pace use the same data and differ by {show(abs(primary - recent))}."
    if policy.get("plans"):
        basis += " Next-day checks replay usage only. They exclude scheduled minimums."
    return dict(title=title, detail=detail, basis=basis, error=error,
                caution="Each check uses the method selected at that point on the accepted data, including corrections. This does not establish cycle-end accuracy or the probability of an overrun.",
                checks=[(day, method, show(predicted), show(actual), show(miss))
                        for day, method, predicted, actual, miss in sample])
