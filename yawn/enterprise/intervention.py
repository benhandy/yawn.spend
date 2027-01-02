"""UTC planning dates for conditional overrun estimates, separate from spend limits."""
from datetime import date, timedelta


def lead_days(policy):
    days = policy.get("lead_days", 3)
    if type(days) is not int or not 0 <= days <= 14:
        raise ValueError("Choose a response time of 0 to 14 whole calendar days.")
    return days


def describe(policy, result, today):
    """Use the earlier primary or recent-pace crossing, never a stress case."""
    days = lead_days(policy)
    plan = dict(lead_days=days, crossing="", deadline="", due=False)
    crossing = min((result[key] for key in ("outlook_crossing", "crossing")
                    if result.get(key)), default="")
    if result.get("status") != "projected" or not crossing:
        if crossing and result.get("status") in ("over", "closed", "stale"):
            detail = f"Recorded spending first exceeded the budget on {crossing}. Check the charges."
        elif result.get("status") in ("watch", "threshold"):
            detail = "No projected crossing date. Recheck after the next complete UTC day."
        else:
            detail = "No response date available for this evidence."
        return plan | dict(detail=detail)

    deadline = date.fromisoformat(crossing) - timedelta(days=days)
    if today > deadline:
        advice = "The planned start date has passed. Check current usage now."
    elif today == deadline:
        advice = "Start today. Waiting could leave too little time."
    else:
        advice = f"Start by {deadline}. Recheck after each complete UTC day."
    if result.get("through") and (today - date.fromisoformat(result["through"])).days > 1:
        advice += " Refresh missing days before acting."
    unit = "day" if days == 1 else "days"
    if result.get("outlook_crossing") == result.get("crossing"):
        basis = "under both the outlook and recent pace"
    elif crossing == result.get("outlook_crossing"):
        basis = "under the selected outlook"
    else:
        basis = "at recent pace"
    return plan | dict(crossing=crossing, deadline=str(deadline), due=today >= deadline,
                       detail=f"Earliest projected crossing on {crossing} {basis}. "
                              f"Allow {days} UTC calendar {unit}, including weekends "
                              f"and holidays. {advice} Exact crossing time is unknown.")


def window(state, today, plan):
    """Compare decisions against the last comparable issued projection, never a refit."""
    before = None
    policy = state["policy"]
    current = True
    for entry in state.get("history", []):
        prior = entry.get("policy") or {}
        if any(prior.get(k) != policy.get(k) for k in ("start", "end", "scope", "kind", "limit")):
            break
        if entry.get("action") in ("ack", "note", "workload", "withdraw"):
            continue
        if current:
            current = False
            continue
        result = entry["result"]
        if (result.get("delayed") or result["status"] != "projected"
                or lead_days(prior) != plan["lead_days"]):
            break
        before = describe(prior, result, date.fromisoformat(entry["at"][:10]))["deadline"]
        break
    deadline = date.fromisoformat(plan["deadline"])
    change = (deadline - date.fromisoformat(before)).days if before else None
    return dict(before=before, change=change, shift=abs(change) if change else 0,
                overdue=deadline < today)
