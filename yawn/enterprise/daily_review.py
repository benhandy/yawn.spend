"""Prioritize one active contract. Saved bills have independent scope and dates."""
from datetime import date, timedelta
from fractions import Fraction

from . import forecast_change, forecast_evidence, intervention, review_context, workload
from .agent_math import number
from .watch_math import _usd


def available_target(policy, rows, result, today):
    return bool(policy["kind"] == "USD" and len(rows) >= 7
                and rows[-1][0] == str(today - timedelta(days=1))
                and (date.fromisoformat(policy["end"]) - today).days >= 7 and result.get("pace")
                and sum(Fraction(v) for _, v in rows[-7:]) > Fraction(7, 100))


def overview(state, coverage, warning, feed, today, owner):
    """Only display active estimates when the full monitor would show them."""
    policy, result, rows = state["policy"], state["result"], state["rows"]
    status = result["status"]
    current = not warning and coverage["current"]
    closed = not warning and coverage["status"] == "closed" and status == "closed"
    due = bool(state.get("followup") and state["followup"] <= str(today))
    facts = forecast_evidence.describe(state, coverage) if current else {}
    decision = facts.get("decision")
    batch = state.get("what_if") if current and workload.current(policy, rows, result, today) else None
    since = review_context.since_decision(state, coverage) if current or closed else None
    response = intervention.describe(policy, result, today) if decision else {}
    label, anchor = "Review budget", "budget-summary"
    if feed and feed["exception"]:
        label, anchor = feed["action"], feed["target"]
    elif not (current or closed):
        if not rows and owner and not warning and not policy["paused"] and not feed and not policy.get("synthetic"):
            label, anchor = "Add daily usage", "daily-upload"
        else:
            label, anchor = "Check coverage", "coverage"
    elif closed:
        label, anchor = "Review the close", "budget-summary"
    elif status == "over":
        label, anchor = "Check charges", "daily"
    elif due and state.get("note"):
        label, anchor = ("Update follow-up", "decision-stage") if owner else ("View follow-up", "decision")
    elif batch or state.get("work", {}).get("hold"):
        label, anchor = ("Review job" if owner else "View job evidence"), "workload"
    elif decision and decision["state"] == "split":
        label, anchor = "Compare forecasts", "calculation"
    elif decision and decision["schedule"]:
        label, anchor = "Review minimums", "plans"
    elif since and since["changes"]:
        label, anchor = "Check changes", "comparison"
    elif not owner and rows:
        label, anchor = "View daily evidence", "daily"
    # A paused result can have no figures. Never mistake a projected crossing
    # for an actual breach at exactly 100% utilization.
    accepted = [Fraction(value) for _, value in rows]
    balance = Fraction(policy["limit"]) - sum(accepted)
    show = _usd if policy["kind"] == "USD" else lambda x: number(x, 6) + " credits"
    prior = None
    if current and len(rows) >= 14:
        prior = show(sum(accepted[-14:-7]) / 7)
    return dict(movement=forecast_change.compare(state, coverage) if decision else None,
                rows=rows, basis=facts.get("basis"), native=state.get("native"),
                observed_excess=show(-balance) if balance < 0 else "", exhausted=balance == 0,
                prior=prior, recorded=show(sum(accepted)) if accepted else "", result=result, coverage=coverage, warning=warning, current=current, closed=closed,
                response=response, decision=decision, detail=facts.get("detail"), since=since,
                batch=batch, work=state.get("work"), priority=state.get("priority"),
                label=label, anchor=anchor, version=state["version"], days=min(7, len(rows)),
                can_try=current and decision and not result.get("exhausted")
                and available_target(policy, rows, result, today))
