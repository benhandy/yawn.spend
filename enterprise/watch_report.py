"""Render only the reviewed monitoring snapshot. No inference from archived invoices."""
from datetime import date
from fractions import Fraction
from itertools import accumulate


def plot(policy, rows, result):
    if not rows or not result.get("used"):
        return None
    days = (date.fromisoformat(policy["end"]) - date.fromisoformat(policy["start"])).days + 1
    totals = list(accumulate(Fraction(r[1]) for r in rows))
    limit = Fraction(policy["limit"])
    forecast = Fraction(result.get("projected_exact") or 0)
    peak = max(limit, totals[-1], forecast)

    def y(value):
        return 190 - round(value * 172 / peak)

    points = ["0,190"] + [f"{round(Fraction(i*600, days))},{y(value)}"
                          for i, value in enumerate(totals, 1)]
    return dict(actual=" ".join(points), boundary=y(limit),
                future=f"{points[-1]} 600,{y(forecast)}" if result.get("projected_exact") else "")


def brief(state):
    policy, result = state["policy"], state["result"]
    lines = ["yawn.spend   /   Budget review · Fictional data", "",
             f"Revision {state['version']} · checked {state['checked']}",
             f"{policy['scope']} · {policy['start']} to {policy['end']} UTC",
             f"Approved {policy['limit']} {policy['kind']} · warning at {policy['threshold']}%",
             "Source · " + ("simulated daily feed" if policy.get("synthetic") else "owner-confirmed daily CSV"),
             "Responsible · workspace owner", "", result["headline"], result["detail"], result["action"]]
    if state.get("original"):
        first = state["original"]
        lines.append(f"First projection · {first['value']} on {first['at']} against {first['limit']} {policy['kind']}")
    if state.get("note"):
        lines.append("Current decision · " + state["note"])
    if state.get("followup"):
        lines.append("Next review · " + state["followup"] + " UTC")
    if policy["kind"] == "credits":
        lines.append("USD per excess credit · " + (policy["rate"] or "unknown"))
    for key, label in [("used", "Recorded"), ("remaining", "Remaining"), ("average", "Cycle daily average"),
                       ("cycle_projection", "Close at cycle average"), ("projected", "Recent pace close"),
                       ("cost", "USD exposure"), ("sustainable", "Daily amount that fits")]:
        if result.get(key):
            lines.append(f"{label} · {result[key]}")
    lines += ["", "Monitoring history · newest first · retained revisions of this cycle"]
    for item in state["history"]:
        if not item.get("policy") or item["action"] == "archive":
            break
        prev = item["result"]
        lines.append(f"{item['at']} · {item['action']} · {prev['headline']} {prev.get('projected','')}")
        if item.get("note") and item["action"] == "note":
            lines.append("Investigation · " + item["note"])
    lines += ["", "The forecast extends up to seven recent complete days at their average pace.",
              "Missing days are never counted as zero. No provider enforcement or proven savings.",
              "", "Complete UTC days · " + policy["kind"]]
    lines += [f"{day}   {amount}" for day, amount in state["rows"]]
    return "\n".join(lines) + "\n"
