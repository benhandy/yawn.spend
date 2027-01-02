"""Matched-cycle metrics from traces. No dependency on a forecast implementation."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from decimal import Decimal


def metrics(events, breach):
    notices = [e for e in events if e["notice"]]
    projections = [e for e in notices if e["status"] == "projected"]
    first = projections[0]["at"] if projections else None
    lead = None
    days = None
    if first and breach:
        end, start = map(datetime.fromisoformat, (breach, first))
        lead = (end-start) // timedelta(hours=1)
        days = (end.date()-start.date()).days
    return dict(first=first, calendar_days=days, conservative_hours=lead,
                projected=len(projections), repeats=max(0, len(projections)-1),
                all_notices=len(notices), active_notices=sum(e["active"] for e in notices),
                all_repeats=max(0, len(notices)-1),
                corrected_projections=sum(e["corrected"] for e in projections))


def differences(pair):
    changes = Counter()
    protected = {"reached", "exhausted", "urgent", "response_due", "plan_shortfall"}
    for a, b in zip(pair["base"], pair["candidate"], strict=True):
        assert a["at"] == b["at"]
        changes["result_changes"] += a["digest"] != b["digest"]
        changes["active_changes"] += a["active"] != b["active"]
        changes["actionable_changes"] += a["actionable"] != b["actionable"]
        changes["duplicate_changes"] += a["duplicate"] != b["duplicate"]
        if a["notice"] and not b["notice"]:
            changes["removed_"+a["status"]] += 1
        if b["notice"] and not a["notice"]:
            changes["added_"+b["status"]] += 1
        # Protect confirmed corrections, observed incidents, first urgency/response and
        # shortfall onsets. Also expose any removals coinciding with *ongoing* flags.
        if a["notice"] and not b["notice"]:
            for key in protected.intersection(a["flags"]):
                changes["removed_with_"+key] += 1
        if a["corrected"]:
            changes["corrections"] += 1
            changes["missing_corrections"] += not b["notice"]
    seen = set()
    for a, b in zip(pair["base"], pair["candidate"], strict=True):
        if a["corrected"] or a["status"] == "over":
            seen.clear()
        flags = protected.intersection(a["flags"])
        mandatory = a["corrected"] or a["status"] in {"missing", "stale", "threshold", "over", "closed"}
        if a["notice"] and (mandatory or flags - seen):
            changes["mandatory"] += 1
            changes["mandatory_lost"] += not b["notice"]
        if a["notice"]:
            seen.update(flags)
    return changes


def summarize(pairs):
    groups = defaultdict(Counter)
    for pair in pairs:
        case = pair["case"]
        policy = case["policy"]
        over = pair["breach"] is not None
        material = sum(map(Decimal, case["amounts"]))*10 >= Decimal(policy["limit"])*11
        count = differences(pair)
        count.update(cycles=1, checks=len(case["checks"]), over=int(over), material=int(material))
        scores = {k: metrics(pair[k], pair["breach"]) for k in ("base", "candidate")}
        pair["metrics"] = dict(material=material, **scores)
        for label, m in scores.items():
            first = m["first"] is not None
            values = {k: v for k, v in m.items() if k not in ("first", "calendar_days", "conservative_hours")}
            values.update(fp=int(first and not over), tp=int(first and over), fn=int(not first and over),
                          tn=int(not first and not over), fp_notices=0 if over else m["projected"],
                          advance=int(first and over and m["conservative_hours"] > 0),
                          same_or_late=int(first and over and m["conservative_hours"] <= 0))
            for n in (1, 3, 7):
                values[f"days_{n}"] = int(first and over and m["calendar_days"] >= n)
                values[f"hours_{24*n}"] = int(first and over and m["conservative_hours"] >= 24*n)
            count.update({label+"_"+k: v for k, v in values.items()})
        a, b = scores["base"]["first"], scores["candidate"]["first"]
        if over:
            count.update(lost=int(bool(a and not b)), delayed=int(bool(a and b and a < b)),
                         gained=int(bool(b and not a)), earlier=int(bool(a and b and b < a)))
        groups["overall"].update(count)
        for key in (case["profile"], policy["kind"], "n"+str(len(case["amounts"])),
                    "cadence"+str(case["cadence"]), "lead"+str(policy["lead_days"]),
                    "freshness"+str(policy["freshness"]),
                    "commitments" if policy.get("plans") else "unplanned",
                    "corrected" if case["error"] else "uncorrected",
                    "material" if material else "other",
                    "gap" if case["gap"] else "no_gap"):
            groups[key].update(count)
    return dict(overall=groups.pop("overall"), groups=dict(sorted(groups.items())))
