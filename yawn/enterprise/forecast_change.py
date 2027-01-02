"""Explain the latest comparable forecast without refitting or changing a saved result."""
from datetime import date
from fractions import Fraction

from .forecast_evidence import _amount

BASIS = ("scope", "kind", "start", "end", "synthetic", "limit", "rate", "batch_example")


def _snapshot(event):
    """Use saved snapshot inputs and exact path totals, never rounded labels."""
    result = event.get("result", {})
    rows = event.get("rows")
    if (not rows or result.get("delayed") or not result.get("outlook_exact")
            or not result.get("projected_exact") or not result.get("method")
            or result.get("through") != rows[-1][0] or event["policy"].get("paused")):
        return
    selected = Fraction(result["outlook_exact"])
    recent = Fraction(result["projected_exact"])
    method = result["method"]
    base = selected
    if method.startswith("Scheduled · "):
        paths = result.get("scenarios", [])
        if len(paths) < 2 or not paths[1].get("exact"):
            return
        base = Fraction(paths[1]["exact"])
    totals = {day: Fraction(value) for day, value in rows}
    if len(totals) != len(rows):
        return
    return dict(selected=selected, recent=recent, model=base - recent, schedule=selected - base,
                method=method.removeprefix("Scheduled · "), totals=totals,
                plans=event["policy"].get("plans", {}))


def compare(state, coverage):
    """Skip notes and acknowledgements. Stop at a gap, reconfiguration or source change."""
    current = state.get("result", {})
    if (not coverage or not coverage.get("current") or coverage.get("status") != "current"
            or current.get("through") != coverage.get("cutoff")):
        return
    new = _snapshot(state)
    if not new:
        return
    policy = state["policy"]
    # The bounded history comes from the same workspace read as the live result.
    latest = state
    for event in state.get("history", []):
        terms = event.get("policy") or {}
        if (any(terms.get(k) != policy.get(k) for k in BASIS)
                or bool(state.get("native")) != bool(event.get("native"))):
            return
        old = _snapshot(event)
        if not old:
            return
        if new == old:
            latest = event
            continue
        if list(old["totals"]) != list(new["totals"])[:len(old["totals"])]:
            return
        return _explain(old, new, event, latest, policy["kind"])


def _explain(old, new, earlier, later, kind):
    before, after = old["totals"], new["totals"]
    revised = [d for d in before if before[d] != after[d]]
    added = [d for d in after if d not in before]
    changed = sum((after[d] - before[d] for d in revised), Fraction())
    extra = sum((after[d] for d in added), Fraction())
    # Selected = recorded + unobserved at recent pace + model premium + minimums.
    # Measured separately on each revision, so even a new cutoff reconciles.
    future = new["recent"] - old["recent"] - changed - extra
    method = new["model"] - old["model"]
    scheduled = new["schedule"] - old["schedule"]
    switched = new["method"] != old["method"]
    plans_changed = new["plans"] != old["plans"]
    if not (revised or switched or plans_changed or scheduled):
        return

    def show(value):
        return _amount(value, kind)

    def signed(value):
        return ("+" if value > 0 else "−" if value < 0 else "") + show(abs(value))

    parts = []
    if revised:
        parts.append(("Corrections to recorded days", signed(changed)))
    if added:
        parts.append(("Newly recorded days", signed(extra)))
    if future:
        parts.append(("Remaining activity at recent pace", signed(future)))
    if method or switched:
        parts.append(("Change of method vs recent pace" if switched else "Model effect vs recent pace", signed(method)))
    if scheduled or plans_changed:
        parts.append(("Effect of scheduled minimums", signed(scheduled)))

    if switched and new["method"].startswith("Trend"):
        days = list(after)
        step = ""
        if len(days) >= 8 and len({after[d] for d in days[-7:]}) == 1 and after[days[-8]] < after[days[-7]]:
            step = " on " + date.fromisoformat(days[-7]).strftime("%d %b").lstrip("0")
        question = (f"Ask the workload owner if the increase{step} was a one-time jump or will continue."
                    if step else "Ask the workload owner if recent changes will continue. A single shift can look like a trend.")
    elif plans_changed or scheduled:
        question = "Check the dates and minimum amounts with the owner before committing more work."
    elif revised:
        question = "Check the revised dates and ask which workloads are expected to repeat."
    else:
        question = "Ask the workload owner which assumptions still match the next run."

    if len(revised) == 1:
        day = revised[0]
        evidence = f"{day} UTC · {show(before[day])} → {show(after[day])}."
    elif revised:
        evidence = f"{len(revised)} earlier daily amounts changed."
    else:
        evidence = "No earlier daily amounts changed."
    evidence += f" {len(added)} new day{'s' if len(added) != 1 else ''}." if added else " Same dates."
    if plans_changed:
        evidence += " Scheduled assumptions changed."
    elif old["plans"]:
        evidence += " Scheduled assumptions stayed the same."

    explanation = ("Compare each method with the recent pace at its own cutoff. "
                   "Scheduled minimums are separate. Figures may differ by rounding.")
    if (switched and revised and old["method"] == "Steady week · v1"
            and not (added or future or old["plans"] or new["plans"])):
        explanation = (f"At the unchanged pace of {later['result']['pace']} a day, the close would be "
                       f"{later['result']['projected']}. "
                       + (f"The correction moved the last {min(14, len(after))} days across the threshold for fitting a trend."
                          if new["method"] == "Trend · v1" else "The correction changed the selected method."))
    rule = ""
    if {new["method"], old["method"]} == {"Trend · v1", "Steady week · v1"}:
        rule = ("The model tests a trend before repeating the last week. Over up to 14 days, "
                "the fitted change must be at least six times the average distance from the line. "
                "No day may miss by more than half that change. A tiny edit near either boundary "
                "can switch the entire forecast. This does not prove that activity is growing or falling.")
    delta = new["selected"] - old["selected"]
    return dict(before=earlier["version"], after=later["version"], previous=earlier["result"]["outlook"],
                current=later["result"]["outlook"], old_method=earlier["result"]["method"],
                new_method=later["result"]["method"], changed=signed(changed), delta=signed(delta),
                parts=parts, question=question, evidence=evidence, explanation=explanation,
                rule=rule, recent=later["result"]["projected"], switched=switched, revised=bool(revised))


def lines(change):
    if not change:
        return []
    return ["", f"Forecast movement · revisions {change['before']} → {change['after']}",
            change["evidence"], f"Earlier · {change['previous']} · {change['old_method']}",
            *[f"{label} · {amount}" for label, amount in change["parts"]],
            f"Revised · {change['current']} · {change['new_method']}",
            f"Total forecast change · {change['delta']} · estimate only",
            f"Recent pace · {change['recent']}", change["explanation"],
            *([change["rule"]] if change["rule"] else []), change["question"], ""]
