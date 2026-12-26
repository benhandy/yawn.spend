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
    return dict(title=title, detail=detail, basis=basis, error=error, decision=decision(policy, result),
                caution="Each check uses the method selected at that point on the accepted data, including corrections. This does not establish cycle-end accuracy or the probability of an overrun.",
                checks=[(day, method, show(predicted), show(actual), show(miss))
                        for day, method, predicted, actual, miss in sample])


# Names describe what would have to continue, never why an observed change happened.
_METHODS = {
    "Trend": ("Trend", "A one-time jump can look like a trend. Check whether the change will last."),
    "After a spike": ("If the spike ends", "Recent pace includes the spike. Check whether it will repeat."),
    "Weekly pattern": ("Weekday pattern", "Check whether the last two weeks reflect the next workload."),
    "New level": ("Last 3 days", "Check whether the last three days are the new normal."),
    "Acceleration": ("Accelerating usage", "Check whether daily increases will keep growing."),
    "Short history": ("Daily average", "Less than a week of data. Check the next complete day."),
    "Steady week": ("Last 7 days", "Check upcoming work against the last seven identical days."),
    "Recent average": ("Last 7 days", "The average includes any spikes. Check upcoming work."),
}


def decision(policy, result):
    """Compare a validated snapshot at issue. Live callers must check coverage first."""
    if (policy.get("paused") or result.get("delayed")
            or result.get("status") not in {"watch", "threshold", "projected"}
            or not result.get("scenarios")):
        return {}
    limit = Fraction(policy["limit"])
    chosen, recent = (Fraction(result[k]) for k in ("outlook_exact", "projected_exact"))

    def impact(value):
        if value == limit:
            return "At budget"
        suffix = " over" if value > limit else " left"
        return _amount(abs(value-limit), policy["kind"]) + suffix

    method = result["method"].removeprefix("Scheduled · ").removesuffix(" · v1")
    label, why = _METHODS.get(method, (method, "Check the forecast assumptions before acting."))
    schedule = ""
    if result.get("planned") and result["method"].startswith("Scheduled · "):
        label += " + plan"
        schedule = f"Daily minimums add {result['plan_lift']} to the {result['plan_base']} usage estimate."
        if result.get("plan_risk"):
            why = "Check the planned dates and amounts before approving more work."
    both = chosen > limit and recent > limit
    distinct = chosen != recent
    if result.get("plan_shortfall"):
        state, title = "shortfall", "Planned minimums exceed the balance."
    elif (chosen > limit) != (recent > limit):
        state, title = "split", "Forecasts disagree."
    elif both:
        state = "over"
        title = "Both estimates exceed budget." if distinct else "Projected over budget."
    elif max(chosen, recent) == limit:
        state, title = "edge", "No room in one estimate." if distinct else "Projected at budget."
    elif result["adverse_risk"]:
        state, title = "sensitive", "Within budget, with a risk."
    else:
        state, title = "fits", "Projected within budget."
    selected, alternative = impact(chosen), impact(recent)
    summary = f"{title} {label} · {selected}."
    if distinct:
        summary += f" Recent pace · {alternative}."
    return dict(state=state, title=title, distinct=distinct, label=label, selected=selected,
                recent=alternative, why=why, schedule=schedule, summary=summary)
