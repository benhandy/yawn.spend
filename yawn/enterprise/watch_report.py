"""Render only the reviewed monitoring snapshot. No inference from archived invoices."""
from datetime import date
from fractions import Fraction
from itertools import accumulate

from . import forecast_change, review_signal, forecast_evidence, intervention, issued, pace_review, review_context, watch_math


def plot(policy, rows, result):
    if not rows or not result.get("used"):
        return None
    days = (date.fromisoformat(policy["end"]) - date.fromisoformat(policy["start"])).days + 1
    totals = list(accumulate(Fraction(r[1]) for r in rows))
    limit = Fraction(policy["limit"])
    forecast = Fraction(result.get("projected_exact") or 0)
    scenarios = result.get("scenarios", [])
    curves = [row["path"] for row in scenarios]
    if curves and not curves[0]:
        curves = watch_math.paths(policy, rows, planned=result.get("planned", False))
    peak = max(limit, totals[-1], forecast, *(Fraction(row["exact"]) for row in scenarios))

    def y(value):
        return 190 - round(value * 172 / peak)

    points = ["0,190"] + [f"{round(Fraction(i*600, days))},{y(value)}"
                          for i, value in enumerate(totals, 1)]
    def project(values):
        return " ".join([points[-1]] + [f"{round(Fraction(i*600, days))},{y(Fraction(value))}"
                         for i, value in enumerate(values, len(rows)+1)])

    future = f"{points[-1]} 600,{y(forecast)}" if result.get("projected_exact") else ""
    recent = future
    shade = ""
    if curves:
        future = project(curves[0])
        bands = [list(map(Fraction, day)) for day in zip(*curves, strict=True)]
        shade = project(map(max, bands)) + " " + " ".join(reversed(project(map(min, bands)).split()))
    return dict(cutoff=round(Fraction(len(rows)*600, days)), actual=" ".join(points), boundary=y(limit), future=future, shade=shade, recent=recent)


def variance(state):
    first = state.get("original") or {}
    if "issued" in state:
        if not state["issued"]:
            return ""
        issue = state["issued"]["issues"][0]
        first = dict(outlook_exact=issue["outlook"], outlook=forecast_evidence._amount(issue["outlook"], state["policy"]["kind"]))
    if state["result"]["status"] != "closed" or first.get("outlook_exact") in (None, ""):
        return ""
    delta = sum(Fraction(amount) for _, amount in state["rows"]) - Fraction(first["outlook_exact"])
    if not delta:
        return "Recorded close matched the first outlook."
    amount = (watch_math._usd(abs(delta)) if state["policy"]["kind"] == "USD"
              else watch_math.number(abs(delta), 6) + " credits")
    direction = "above" if delta > 0 else "below"
    return f"Recorded close was {amount} {direction} the first outlook of {first['outlook']}."


def stage(event):
    return {"investigate": "Investigation", "plan": "Planned action",
            "reported": "Owner-reported action", "reviewed": "Outcome reviewed"}.get(
                event.get("decision"), "Owner note")


def brief(state, coverage=None):
    policy, result = state["policy"], state["result"]
    provenance = state.get("provenance")
    evidence = forecast_evidence.describe(state, coverage)
    decision = evidence.get("decision")
    overview = [result["headline"]]
    action = result["action"]
    if decision:
        overview = [decision["summary"], decision["why"]]
        if decision["schedule"]:
            overview.append(decision["schedule"])
        if result["reached"]:
            overview.insert(0, f"Recorded usage has reached the {policy['threshold']}% threshold.")
    elif coverage and coverage["status"] != "current" and result["status"] in {"watch", "projected", "threshold"}:
        overview = [coverage["label"] + " · Last accepted estimate only.", result["headline"]]
        action = coverage["action"]
    lines = ["yawn.spend   /   Budget review · Fictional data", "",
             f"Revision {state['version']} · checked {state['checked']}",
             f"{policy['scope']} · {policy['start']} to {policy['end']} UTC",
             f"Approved {policy['limit']} {policy['kind']} · warning at {policy['threshold']}%",
             "Source · " + ("simulated daily feed" if policy.get("synthetic") else
                           "fictional batch example" if policy.get("batch_example") else
                           "accepted native cost export" if state.get("native") else
                           "scheduled " + provenance["kind"] if provenance else "owner-confirmed daily CSV"),
             "Responsible · workspace owner", "", *overview, result["detail"], action]
    lines += forecast_change.lines(forecast_change.compare(state, coverage))
    if policy.get("plans"):
        lines += ["", "Scheduled spending · owner assumptions, one minimum per UTC day",
                  "A covered day uses recorded usage only. No invoice match or payment is inferred."]
        for day, item in policy["plans"].items():
            status = "Covered" if state["rows"] and day <= state["rows"][-1][0] else "Scheduled"
            lines.append(f"{day} · {item['type']} · {item['label']} · {item['amount']} {policy['kind']} · {status}")
        if result.get("planned"):
            lines.append(f"Daily minimums total {result['plan_minimum']}. They apply to the selected outlook and any workload comparison.")
        else:
            lines.append("No scheduled adjustment applied.")
    example = review_signal.sensitivity(state, coverage)
    if example and not state.get("work"):
        lines += ["", f"What if {example['day']} ({example['peak']}) does not repeat?",
                  f"Using the other six days’ average for {example['days']} days gives an estimated "
                  f"{example['close']} at close. All recorded charges remain. The warning still applies."]
    if state.get("work"):
        job = state["work"]
        lines += ["", f"Owner assumption · {job['reference']} · {job['status']} {job['next']}",
                  f"Confirmed {job['as_of']} · revision {job['revision']} · {job['day']} · "
                  f"{job['amount']} of {job['recorded']} {policy['kind']}"]
        if job.get("digest"):
            lines.append(f"Source row {job['line']} · {job['ref']} · SHA-256 {job['digest']}")
        if state.get("what_if") and coverage and coverage.get("current"):
            batch = state["what_if"]
            lines += [f"Conditional close · {batch['close']} · {batch['impact']} · current outlook {batch['outlook']}",
                      f"Approximate future pace {batch['pace']} × {batch['days']} days plus any stated rerun and "
                      f"{batch['floor_lift']} above that path for scheduled minimums.",
                      f"Calculated before rounding. Comparison expires by {batch['expires']} UTC.",
                      "Recorded usage and warning decisions are unchanged. A rerun or late charges can change the outcome."]
        else:
            lines.append(job.get("hold", "Workload comparison unavailable."))
    if state.get("priority"):
        lines += [state["priority"] + " · " + state["rationale"],
                  "Acknowledged · " + ("yes" if state.get("acknowledged") else "no")]
    if coverage:
        lines += ["Evidence · " + coverage["label"] + " · " + coverage["detail"],
                  "Provider publication time · unknown"]
        for key in ("checked", "success", "accepted", "evaluated"):
            if coverage[key]:
                lines.append(f"Local {key} · {coverage[key]}")
    if state.get("file_digest"):
        lines.append("Owner-confirmed CSV · SHA-256 " + state["file_digest"])
    if provenance:
        lines.extend(f"Source {key} · {value}" for key, value in sorted(provenance.items()))
    plan = intervention.describe(policy, result, date.fromisoformat(state["checked"][:10]))
    lines.append(f"Response allowance · {plan['lead_days']} UTC calendar days")
    if plan["deadline"] and not policy.get("paused") and (not coverage or coverage["status"] == "current"):
        lines += [f"Review start · {plan['deadline']} UTC at this check", plan["detail"]]
    if result.get("outlook"):
        lines += [f"Outlook · {result['outlook']} · {result['method']}", result["reason"],
                  "Alternative assumptions follow. No probabilities assigned."]
        for case in result["scenarios"]:
            lines.append(f"{case['name']} · {case['total']} · {case['assumption']}" +
                         (" First projected over " + case["crossing"] if case["crossing"] else ""))
    if evidence:
        lines += ["", evidence["title"], evidence["detail"], evidence["basis"],
                  evidence["error"], evidence["caution"]]
        for day, method, predicted, actual, miss in evidence["checks"]:
            lines.append(f"{day} UTC · {method} · estimated {predicted} · recorded {actual} · absolute miss {miss}")
        lines.append("")
    comparison = pace_review.explain(state, coverage)
    if comparison:
        lines += ["Spreadsheet comparison", comparison["title"], comparison["message"]]
        if "sheet" in comparison:
            lines += [f"Spreadsheet · {comparison['math']} = {comparison['sheet']}", comparison["assumption"]]
    prior = review_context.adjacent_close(state)
    if prior:
        lines += [f"Previous close · revision {prior['version']} · {prior['policy']['start']} to "
                  f"{prior['policy']['end']} UTC · {prior['result']['used']}"]
        if prior.get("note"):
            lines.append(f"Previous {stage(prior)} · {prior['note']}")
    since = review_context.since_decision(state, coverage)
    if since:
        lines.append(f"Since owner note · revision {since['version']} · {since['summary']}")
        for day, then, now in since["changes"]:
            prior_value = "New day" if then is None else then
            lines.append(f"{day} · {prior_value} → {now} {policy['kind']}")
        if since["outlook"]:
            lines.append(since["outlook"] + " Estimates only. A change cannot establish the effect of a decision.")
    correction = review_context.correction_review(state)
    if correction:
        lines += [f"Latest correction · revisions {correction['before']} to {correction['after']} "
                  f"· revised days only · {policy['kind']}"]
        if correction.get("summary"):
            lines.append(correction["summary"])
        if correction.get("projection"):
            lines.append(correction["projection"])
        lines += [f"{day} · {before} → {after}" for day, before, after in correction["changes"]]
    review = issued.describe(state.get("issued"))
    if review:
        lines += ["", "Forecasts as issued", review["summary"]]
        for title, body in review["blocks"]:
            lines += [title, *body]
        lines += [review["note"], ""]
    if variance(state):
        lines.append(variance(state))
    if state.get("original"):
        first = state["original"]
        lines.append(f"First projection · {first['value']} on {first['at']} against {first['limit']} {policy['kind']}")
    if state.get("note"):
        lines.append("Stage · " + stage(state))
        lines.append("Current decision · " + state["note"])
    if state.get("followup"):
        lines.append("Next review · " + state["followup"] + " UTC")
    if policy["kind"] == "credits":
        lines.append("USD per excess credit · " + (policy["rate"] or "unknown"))
    for key, label in [("used", "Recorded"), ("remaining", "Remaining"), ("average", "Cycle daily average"),
                       ("cycle_projection", "Close at cycle average"), ("projected", "Recent pace close"),
                       ("cost", "USD exposure at recent pace" if result["status"] != "closed" else "USD exposure at close"),
                       ("sustainable", "Daily amount that fits")]:
        if result.get(key):
            lines.append(f"{label} · {result[key]}")
    lines += ["", "Monitoring history · newest first · retained revisions of this cycle"]
    for item in state["history"]:
        if not item.get("policy") or item["action"] == "archive":
            break
        prev = item["result"]
        lines.append(f"{item['at']} · {item['action']} · {prev['headline']}"
                      + (f" Recent pace · {prev['projected']}" if prev.get("projected") else ""))
        if item["action"] == "workload" and item.get("work"):
            job = item["work"]
            lines.append(f"Owner assumption · {job['reference']} · {job['status']} {job['next']} · "
                         f"conditional close then {item.get('what_if', {}).get('close', 'withheld')}")
        if item.get("note") and item["action"] == "note":
            lines.append(stage(item) + " · " + item["note"])
    lines += ["", "The recent pace comparison extends up to seven recent complete days at their average pace.",
              "Missing days are never counted as zero. No provider enforcement or proven savings.",
              "", "Complete UTC days · " + policy["kind"]]
    lines += [f"{day}   {amount}" for day, amount in state["rows"]]
    return "\n".join(lines) + "\n"
