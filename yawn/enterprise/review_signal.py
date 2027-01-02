"""Explain a saved decision without recomputing it or looking beyond its cutoff."""
from datetime import date, timedelta
from fractions import Fraction

from .agent_math import number
from .watch_math import _usd


def sensitivity(state, coverage):
    """One transparent what-if. Every recorded amount stays in the balance."""
    policy, result, rows = state["policy"], state["result"], state["rows"]
    if (not coverage or not coverage.get("current") or policy.get("paused")
            or policy.get("plans") or result.get("planned") or result.get("delayed")
            or result.get("status") != "projected" or not result.get("projected_risk")
            or len(rows) < 7 or rows[-1][0] != coverage["cutoff"]
            or result.get("through") != rows[-1][0]):
        return None
    recent = [Fraction(v) for _, v in rows[-7:]]
    peak = max(recent)
    if recent.count(peak) != 1 or peak <= 2 * sorted(recent)[3]:
        return None
    left = (date.fromisoformat(policy["end"]) - date.fromisoformat(rows[-1][0])).days
    if left <= 0:
        return None
    other = (sum(recent) - peak) / 6
    close = sum(Fraction(v) for _, v in rows) + left * other
    gap = close - Fraction(policy["limit"])
    show = _usd if policy["kind"] == "USD" else lambda v: number(v, 6) + " credits"
    outcome = f"{show(abs(gap))} {'over' if gap > 0 else 'left'}" if gap else "exactly on budget"
    return dict(day=rows[len(rows) - 7 + recent.index(peak)][0], peak=show(peak), pace=show(other),
                days=left, outcome=outcome, close=show(close))


def changes(history, owner):
    """Latest milestones in the current cycle, linked to immutable revisions."""
    recent = []
    for item in history:
        if not item.get("policy") or item.get("archived"):
            break
        recent.append(item)
    for index, item in enumerate(recent):
        prior = recent[index+1] if index+1 < len(recent) else None
        result = item["result"]
        action = item["action"]
        labels = []
        if action == "ack":
            labels.append("Owner acknowledged the warning")
        elif action in {"workload", "withdraw"}:
            labels.append("Workload assumption saved" if action == "workload" else "Workload assumption removed")
        elif action == "note":
            labels.append("Decision updated")
        elif action in {"pause", "resume"}:
            labels.append("Monitoring paused" if action == "pause" else "Monitoring resumed")
        elif action in {"plan", "unplan"}:
            labels.append("Schedule updated" if action == "plan" else "Scheduled minimum removed")
        elif prior:
            old = prior["result"]
            if item["policy"]["limit"] != prior["policy"]["limit"]:
                labels.append("Budget changed")
            if item["rows"][:len(prior["rows"])] != prior["rows"]:
                labels.append("Earlier amounts corrected")
            if result.get("delayed") and not old.get("delayed"):
                labels.append("Reporting behind")
            elif result["status"] != old["status"]:
                labels.append(dict(stale="Evidence overdue", projected="Possible overrun",
                                   threshold="Review threshold reached", over="Recorded overrun",
                                   closed="Cycle closed", watch=result["headline"],
                                   missing="More evidence needed").get(result["status"], result["headline"]))
            elif result.get("method") and result["method"] != old.get("method"):
                labels.append("Forecast method changed")
        if owner and item.get("notice"):
            labels.append("Local notice")
        if labels:
            yield dict(version=item["version"], at=item["at"][:10], text=" · ".join(labels))


def guidance(state, coverage):
    result = state["result"]
    if (result.get("status") != "projected" or not coverage.get("current")
            or not result.get("through") or coverage["cutoff"] != result["through"]
            or state["policy"].get("paused") or result.get("delayed")):
        return None
    return dict(next_day=str(date.fromisoformat(result["through"])+timedelta(days=1)),
                spike=sensitivity(state, coverage))
