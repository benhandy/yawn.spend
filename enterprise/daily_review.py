"""Prioritize one active contract. Saved bills have independent scope and dates."""
from datetime import date, timedelta

from . import forecast_evidence, intervention, review_context, workload


def available_target(policy, rows, result, today):
    return bool(policy["kind"] == "USD" and len(rows) >= 7
                and rows[-1][0] == str(today - timedelta(days=1))
                and (date.fromisoformat(policy["end"]) - today).days >= 7 and result.get("pace"))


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
    return dict(result=result, coverage=coverage, warning=warning, current=current, closed=closed,
                response=response, decision=decision, detail=facts.get("detail"), since=since,
                batch=batch, work=state.get("work"), priority=state.get("priority"),
                label=label, anchor=anchor, version=state["version"], days=min(7, len(rows)),
                can_try=current and decision and not result.get("exhausted")
                and available_target(policy, rows, result, today))
