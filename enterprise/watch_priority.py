"""Decide when to interrupt a reviewer without changing the financial result."""
from datetime import date, timedelta
from fractions import Fraction

from . import forecast_evidence


ACTIVE = {"missing", "stale", "threshold", "projected", "over"}
OPEN = {"watch", "projected", "threshold"}


def _signal(policy, result):
    """Priority for a forecast alone. Observed facts always take precedence."""
    if not result.get("through"):
        # Legacy partial snapshots cannot establish eligibility for deferral.
        return True, "Check the projection against the original evidence."
    days = (date.fromisoformat(result["through"]) - date.fromisoformat(policy["start"])).days + 1
    if result.get("plan_risk"):
        # A distant, conditional plan alone stays visible on Watch. Never
        # defer a shortfall, a usage crossing or the owner's response window.
        if (not result.get("projected_risk") and not result.get("plan_shortfall")
                and result.get("first_plan_step", 0) > 1 + max(7, policy.get("lead_days", 3))):
            return False, "Only the schedule crosses. Review before the first planned day enters the response window."
        return True, "Scheduled spending puts the outlook over budget. Check dates and approval lead time."
    method = result["method"].removeprefix("Scheduled · ")
    if result["outlook_risk"] and method == "Steady week · v1":
        return True, "Repeating the last seven identical daily amounts would exceed the budget."
    if result["outlook_risk"] and method == "Acceleration · v1":
        return True, "A week of accelerating usage would exceed the budget if the pattern continues."
    if days < 10:
        return False, "Fewer than ten days of evidence. Watch for a sustained rise or an imminent crossing."
    if result["outlook_risk"] and method == "Trend · v1":
        return True, "The trend points above budget after at least ten days of evidence."
    low = min(Fraction(result["outlook_exact"]), Fraction(result["projected_exact"]))
    if low * 100 >= 115 * Fraction(policy["limit"]):
        return True, "Both the outlook and recent pace put the close at least 15% over budget."
    if not (result["outlook_risk"] and result["projected_risk"]):
        return False, "Only one estimate crosses the limit and the crossing is outside the urgent window."
    return False, "At least one estimate is less than 15% over and neither crosses within three days."


def _near_term(policy, result):
    """Allow time for another missed check before the urgent three-day floor."""
    if (policy.get("freshness") != 0 or not result.get("through")
            or not (result.get("outlook_risk") and result.get("projected_risk"))):
        return False
    today = date.fromisoformat(result["through"]) + timedelta(days=1)
    if (today - date.fromisoformat(policy["start"])).days < 4:
        return False
    dates = [date.fromisoformat(result[key]) for key in ("crossing", "outlook_crossing")
             if result.get(key)]
    return len(dates) == 2 and max(dates) <= today + timedelta(days=7)


def _covered(old, policy, result):
    """Can a second signal stay in the immediately preceding open review?"""
    prior = old["result"]
    if (policy.get("quiet_repeats") is not True or policy != old["policy"]
            or policy.get("plans") or old["acknowledged"] or not old.get("notice")
            or prior.get("outlook_risk") is not False):
        return False
    for snapshot in (prior, result):
        if (snapshot.get("status") != "projected" or snapshot.get("delayed")
                or not snapshot.get("projected_risk") or not snapshot.get("crossing")
                or not snapshot.get("through") or not snapshot.get("projected_exact")
                or snapshot.get("planned") or snapshot.get("plan_shortfall")):
            return False
    if not (result.get("outlook_crossing") and result.get("outlook_exact")):
        return False
    # Protect time left as well as the absolute UTC date. A check arriving
    # a day later with the same deadline has already lost a day to act.
    elapsed = date.fromisoformat(result["through"]) - date.fromisoformat(prior["through"])
    earliest = min(result["crossing"], result["outlook_crossing"])
    return (elapsed == timedelta(days=1)
            and date.fromisoformat(earliest) >= date.fromisoformat(prior["crossing"]) + elapsed
            and max(Fraction(result["projected_exact"]), Fraction(result["outlook_exact"]))
            <= Fraction(prior["projected_exact"]))


def transition(old, policy, result, corrected=False):
    """Keep independent escalation memory through temporary dips in projected risk."""
    prior = old["result"]
    status = result["status"]
    active = status in ACTIVE
    same = prior.get("status") == status
    terms = any(policy.get(k) != old["policy"].get(k) for k in ("limit", "threshold", "rate"))
    # Reviewing the hold cannot acknowledge the restored financial result.
    if prior.get("status") == "stale" and status != "stale":
        old = dict(old, acknowledged=False)
    ongoing = status in OPEN and prior.get("status") in OPEN
    continuing = (same or ongoing) and not corrected and not terms
    # Staleness is a separate evidence incident. Remember only the escalation
    # marks, never an estimate or acknowledgement, across an unchanged hold.
    carry = {}
    restored_shortfall = False
    if not (corrected or terms) and old["policy"].get("lead_days", 3) == policy.get("lead_days", 3):
        if status == "stale":
            if prior.get("status") in OPEN and old.get("review_open"):
                carry = {k: old[k] for k in ("review_open", "pace_mark", "outlook_mark",
                         "urgent_seen", "response_seen", "outlook_seen") if k in old}
                if prior.get("plan_shortfall"):
                    carry["shortfall_seen"] = True
            elif same:
                carry = old.get("interrupted", {})
            if policy.get("plans") != old["policy"].get("plans"):
                carry = {k: v for k, v in carry.items() if k != "shortfall_seen"}
        elif prior.get("status") == "stale" and status in OPEN and old.get("interrupted"):
            old = dict(old, **old["interrupted"])
            continuing = True
            restored_shortfall = (old.get("shortfall_seen", False)
                                  and policy.get("plans") == old["policy"].get("plans"))
    # A late report justifies a margin for the next interruption. Reset at
    # cycle boundaries, not when corrected amounts arrive.
    gaps = status == "stale" or old.get("had_gap", False)
    band = result.get("risk_band", 0)
    outlook = result.get("outlook_band", 0)
    previous = old.get("outlook_peak", 0)
    urgent = status == "projected" and result.get("urgent", False)
    seen = continuing and old.get("urgent_seen", False)
    # Acknowledging a projection does not acknowledge a later response window.
    # Keep the three-day escalation independent and avoid replaying an old
    # deadline after an upgrade or a change in the owner's lead time.
    due = status == "projected" and result.get("response_due", False)
    same_lead = old["policy"].get("lead_days", 3) == policy.get("lead_days", 3)
    response_seen = continuing and same_lead and old.get("response_seen", prior.get("response_due", False))
    reviewed = continuing and old.get("review_open", prior.get("status") == "projected")
    pace_mark = old.get("pace_mark", old["peak"])
    outlook_mark = old.get("outlook_mark", previous)
    actionable = active
    joined = False
    message = ""
    reason = result["headline"]
    if corrected:
        message, reason = "Corrected evidence", "Earlier usage changed. Review the revised result."
    elif status == "closed" and not same and (result["reached"] or old["active"]):
        message, reason = "Cycle closed", "All days are recorded. Reconcile the final total."
    elif active and terms and (same or ongoing):
        message = "Risk increased" if band > old["peak"] else "Budget terms changed"
        reason = "The terms changed. Check the result against the revised budget."
    elif status in ("stale", "missing", "over"):
        if not same:
            message = "Attention needed"
        elif (band > old["peak"] or result.get("reached") and not prior.get("reached")
              or result.get("exhausted") and not prior.get("exhausted")
              or status == "stale" and result.get("crossing") and not prior.get("crossing")):
            message = "Risk increased"
        else:
            reason = "This warning is still open. No new escalation."
    elif active:
        if result.get("exhausted") and not prior.get("exhausted"):
            message, reason = "Risk increased", "Recorded usage has exhausted the budget."
        elif result.get("reached") and not prior.get("reached"):
            message, reason = "Risk increased", "Recorded usage has reached the review threshold."
        elif result.get("plan_shortfall") and not prior.get("plan_shortfall") and not restored_shortfall:
            message = "Review now"
            reason = "Planned minimums alone exceed the remaining budget."
        elif urgent and not seen:
            message, reason = "Review now", "A projection crosses the limit within three days or sooner."
        elif reviewed and result.get("outlook_risk") and not old.get("outlook_seen", previous >= 10):
            # A new deadline or a material band change always interrupts,
            # even if agreement would otherwise be the displayed reason.
            if (not (due and not response_seen) and band < pace_mark + 3
                    and outlook < outlook_mark + 3 and _covered(old, policy, result)):
                joined = True
                reason = ("Both estimates now exceed budget. The higher estimate has not risen "
                          "and you have as much time to act. Review the open warning.")
            else:
                message, reason = "Risk increased", "The primary outlook now also projects an overrun."
        elif reviewed and status == "projected" and (
                band >= pace_mark + 3 and result.get("projected_risk")
                or outlook >= outlook_mark + 3 and result.get("outlook_risk")):
            message = "Risk increased"
            reason = "A projection rose at least three 10%-of-budget bands since an earlier alert."
        elif due and not response_seen and (not reviewed or same_lead):
            message = "Review now"
            reason = (f"A projection leaves at most {policy['lead_days']} calendar days to respond. "
                      "Check the latest charges before deciding.")
        elif status == "projected" and not reviewed:
            actionable, reason = _signal(policy, result)
            if not actionable and gaps and _near_term(policy, result):
                actionable = True
                reason = ("Both estimates cross the budget within a week. "
                          "Reporting has fallen behind before. Check planned usage now.")
            if actionable:
                message = "Attention needed"
            elif result.get("reached"):
                actionable, reason = True, "The recorded threshold still applies. No new escalation."
        else:
            reason = "This risk has already been flagged. No new escalation."
    elif old["active"] and status != "paused" and old.get("actionable", True):
        message = "Review updated"
        reason = ("Risk unresolved. Refresh the missing days before relying on this update."
                  if result.get("delayed") else "The previous warning has cleared.")

    if message:
        # Wording is applied after escalation, identically in replay and persistence.
        choice = forecast_evidence.decision(policy, result) if status == "projected" else {}
        message += " · " + (choice["summary"] if choice.get("distinct") else result["headline"])
        if status == "projected" and result.get("delayed"):
            message += " Reporting behind. Refresh missing days before acting."
    opened = reviewed or status == "projected" and actionable
    remember = continuing and (reviewed or same and status != "projected")
    # Anchor escalation to notified levels. Gradual increases must accumulate.
    if reviewed and not (message and actionable):
        pace, primary = pace_mark, outlook_mark
    elif reviewed:
        pace, primary = max(pace_mark, band), max(outlook_mark, outlook)
    else:
        pace, primary = band, outlook
    return dict(**({"joined_review": True} if joined else {}), active=active, actionable=actionable, interrupted=carry, had_gap=gaps,
                pace_mark=pace, outlook_mark=primary,
                outlook_seen=bool(opened and (result.get("outlook_risk") or
                                  reviewed and old.get("outlook_seen", previous >= 10))),
                priority="Review now" if actionable else "Watch" if active else "Update",
                rationale=reason, peak=max(band, old["peak"]) if remember else band,
                outlook_peak=max(previous, outlook) if remember else outlook,
                review_open=opened, urgent_seen=urgent or seen,
                response_seen=due or response_seen, notice=message,
                delivery="Local simulation · no email sent" if message else "",
                acknowledged=active and old["acknowledged"] and not message)
