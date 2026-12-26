"""Single-scope UTC monitoring from complete observations. No I/O or wall clock."""
from datetime import date
from fractions import Fraction
from itertools import accumulate
import re

from forecast import DAY, Plan, amount, iso_day, scenarios
from planner import deadline, safe_target

from . import intervention
from . import commitments
from .agent_math import number
from .watch_outlook import alternatives, outlook


def scenario(stage):
    """Fixed review cutoffs. Never expose subsequent observations to a forecast."""
    if type(stage) is not int or stage not in range(4):
        raise ValueError("Choose one of the four monitoring dates.")
    policy = dict(start="2026-04-01", end="2026-04-30", kind="USD", limit="180000",
                  rate="", threshold=95, freshness=0, scope="Northstar / production", paused=False)
    amounts = ["4500"] * 7 + ["8000"] * 7 + ["5000"] * 16
    count = (7, 14, 21, 30)[stage]
    rows = [[f"2026-04-{i:02d}", total] for i, total in enumerate(amounts[:count], 1)]
    return policy, rows, date(2026, 4, 1) + DAY * count


def _decimal(value, places, label):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,%d})?" % places, value):
        raise ValueError(f"{label} needs up to 12 digits and at most {places} decimal places.")
    return amount(value, label)


def _inputs(policy, rows, today):
    if (not isinstance(policy, dict) or type(today) is not date
            or not isinstance(policy.get("scope"), str) or not policy["scope"].strip()
            or policy.get("kind") not in ("USD", "credits")
            or type(policy.get("paused", False)) is not bool):
        raise ValueError("Choose one named USD budget or credit pool and a UTC evaluation date.")
    start, end = iso_day(policy.get("start")), iso_day(policy.get("end"))
    if not 0 <= (end - start).days <= 365:
        raise ValueError("Use one inclusive cycle of 1 to 366 days.")
    for name, low, high in (("threshold", 1, 100), ("freshness", 0, 366)):
        if type(policy.get(name)) is not int or not low <= policy[name] <= high:
            raise ValueError(f"Choose a {name} between {low} and {high}.")
    intervention.lead_days(policy)
    money = policy["kind"] == "USD"
    places = 2 if money else 6
    limit = _decimal(policy.get("limit"), places, "Budget")
    if not limit:
        raise ValueError("Use a positive budget.")
    price = policy.get("rate", "")
    if money and price != "":
        raise ValueError("Only a credit allowance can have a conversion rate.")
    rate = Fraction(1) if money else _decimal(price, 9, "USD rate") if price != "" else None
    values = []
    if not isinstance(rows, (list, tuple)) or len(rows) > (end-start).days + 1:
        raise ValueError("Provide at most one observation per cycle day.")
    for i, row in enumerate(rows):
        day = start + i * DAY
        if not isinstance(row, (tuple, list)) or len(row) != 2 or row[0] != day.isoformat():
            raise ValueError(f"Expected {day}. Check for gaps, repeated dates or out-of-order entries.")
        if day >= today:
            raise ValueError(f"Use fully closed UTC days only. {day} is incomplete.")
        values.append(_decimal(row[1], places, f"Usage on {day}"))
    return Plan(start, end, limit, rate or Fraction(), 7), values, rate


def _usd(value):
    if value > 0 and not round(value * 100):
        return "<$0.01"
    return "$" + number(value, money=True).removesuffix(".00")


def _percent(value):
    # Avoid displaying a crossed whole-percent threshold on either side of equality.
    floor = (value * 100) // 1
    if value != Fraction(floor, 100):
        if value < Fraction(1, 100):
            return "<0.01%"
        if floor % 100 == 99:
            return f"<{(floor + 1)//100:,}%"
        if floor % 100 == 0:
            return f">{floor//100:,}%"
    return number(Fraction(floor, 100)) + "%"


def paths(policy, rows, *, planned=False):
    """For charts of validated, forecastable snapshots too long to store daily paths."""
    left = (iso_day(policy["end"]) - iso_day(policy["start"])).days + 1 - len(rows)
    values = [Fraction(v) for _, v in rows]
    floors = commitments.floors(policy, iso_day(rows[-1][0])) if planned else None
    return [list(map(str, totals)) for _, _, totals in alternatives(values, left, floors)]


def evaluate(policy, rows, today):
    """Compute decisions on fractions. Round only when producing display strings."""
    plan, values, rate = _inputs(policy, rows, today)
    commitments.checked(policy)
    money = policy["kind"] == "USD"

    def show(value):
        return _usd(value) if money else number(value, 6) + " credits"

    result = dict(status="", headline="", detail="", action="", used="", remaining="", pace="",
                  projected="", excess="", crossing="", sustainable="", cost="", through="",
                  reached=False, projected_risk=False, risk_band=0, excess_exact="", average="",
                  utilized="", elapsed="", cycle_projection="", headroom="", reduction="",
                  wait_cost="", deadline="", lead_days="", actual_excess="", projected_exact="",
                  outlook="", outlook_exact="", outlook_risk=False, outlook_crossing="",
                  outlook_band=0, outlook_excess="", outlook_headroom="", method="", reason="",
                  lower="", upper="", earliest="", latest="", adverse_risk=False, scenarios=[],
                  urgent=False, exhausted=False)

    def finish(status, headline, detail, action):
        if result.get("delayed") and policy.get("plans") and status in {"projected", "watch", "threshold"}:
            headline += " Scheduled minimums excluded until reporting catches up."
        output = result | dict(status=status, headline=headline, detail=detail, action=action)
        if status == "projected" and policy.get("lead_days", 3) > 3:
            output["response_due"] = intervention.describe(policy, output, today)["due"]
        return output

    if policy.get("paused"):
        return finish("paused", "Monitoring paused.", "No new estimate was issued.",
                      "Resume when the budget and data are ready.")
    if not values:
        return finish("missing", "Waiting for complete days.", "There is no usage evidence yet.",
                      f"Start with {plan.start}. Include only complete UTC days.")

    through = plan.start + (len(values) - 1) * DAY
    left = (plan.end - through).days
    used = sum(values)
    balance = plan.allowance - used
    result.update(used=show(used), remaining=show(max(0, balance)), through=str(through),
                  utilized=_percent(100*used/plan.allowance),
                  elapsed=number(Fraction(100*len(values), len(values)+left)) + "%")
    lag = (today - through).days - 1
    limit = plan.allowance
    reached = used * 100 >= limit * policy["threshold"]
    result.update(reached=reached, exhausted=balance <= 0, risk_band=used * 10 // limit, actual_excess=show(max(0, -balance)))
    if balance < 0:
        first = next(i for i, total in enumerate(accumulate(values)) if total > limit)
        result["crossing"] = str(plan.start + first * DAY)
    if left and (today > plan.end or lag > policy["freshness"]):
        known = ""
        if balance < 0:
            known = f" Already {show(-balance)} over as of {through}. First over on {result['crossing']}."
        elif reached:
            known = f" {policy['threshold']}% threshold reached by {through}."
        return finish("stale", "Evidence overdue." + known,
                      f"{show(used)} recorded through {through}. Forecast withheld.",
                      f"Refresh the export from {through + DAY}. Do not fill missing days with zero.")
    if not left:
        result.update(excess=result["actual_excess"], excess_exact=str(max(0, -balance)),
                      cost=_usd(max(0, -balance)*rate) if rate is not None else "")
        outcome = show(-balance) + " over" if balance < 0 else show(balance) + " left"
        return finish("closed", f"Cycle closed with {outcome}.",
                      f"{show(used)} recorded against {show(limit)} through {through}.",
                      "Reconcile the closing statement. A change alone does not prove savings.")

    if lag:
        result["delayed"] = True
    actual = f"{show(used)} recorded against {show(limit)} through {through}."
    if len(values) < 3 and not reached:
        return finish("missing", "More evidence needed.", actual,
                      "Supply at least three complete days to estimate the close.")

    method = "Fewer than three days. No forecast yet."
    action = "Recheck the next complete UTC day."
    if len(values) >= 3:
        cycle, recent = scenarios(plan, values, through + DAY)
        excess = max(0, recent.end_total - limit)
        result.update(average=show(cycle.pace), cycle_projection=show(cycle.end_total),
                      projected=show(recent.end_total), projected_exact=str(recent.end_total),
                      projected_risk=bool(recent.first_over), pace=show(recent.pace),
                      risk_band=recent.end_total * 10 // limit, excess=show(excess),
                      excess_exact=str(excess), headroom=show(max(0, limit - recent.end_total)),
                      cost=_usd(recent.over_cost) if rate is not None else "")
        floors = commitments.floors(policy, through) if not lag else {}
        result.update(outlook(values, left, through, limit, show, lag, floors))
        if floors:
            cases = result["scenarios"]
            base = cases[1] if cases[0]["name"].startswith("Scheduled · ") else cases[0]
            lift = Fraction(result["outlook_exact"]) - Fraction(base["exact"])
            total = sum(floors.values())
            result.update(plan_shortfall=show(total - balance) if 0 <= balance < total else "",
                          planned=True, first_plan_step=min(floors), plan_base=base["total"], plan_lift=show(lift),
                          plan_minimum=show(total),
                          plan_risk=result["outlook_risk"] and not base["crossing"])
            result["reason"] += (f" Usage-only outlook {base['total']}. "
                                 f"Scheduled increase {show(lift)}.")
        result["urgent"] = any(d and (iso_day(d)-today).days <= 3 for d in
                               (result["outlook_crossing"], str(recent.first_over or "")))
        window = min(7, len(values))
        method = (f"Last {window} complete days through {through} averaged {result['pace']} a day. "
                  f"At that pace the close on {plan.end} would be about {result['projected']}.")
        if recent.first_over:
            result.update(crossing=str(recent.first_over), lead_days=str(max(0, (recent.first_over-today).days)))
        if lag:
            action = "Refresh to yesterday before choosing a new daily pace."
            method += f" Includes {lag} unobserved past days at the same pace."
        elif floors:
            target = commitments.daily_target(balance, left, floors)
            if target is None:
                action = (f"Planned minimums exceed the remaining budget by {result['plan_shortfall']}. "
                          "Check dates and request approval or move work.")
            else:
                scale = 100 if money else 10**6
                result["sustainable"] = show(Fraction((target * scale) // 1, scale))
                action = (f"Keep daily totals at or below {result['sustainable']}, except on days with a "
                          "higher minimum. On those days allow only the planned amount.")
        elif balance >= 0:
            target = safe_target(balance, left) if money else Fraction((balance*10**6)//left, 10**6)
            result["sustainable"] = show(target)
            action = f"Stay at or below {show(target)} a day from {today} to fit."
            if excess:
                result["reduction"] = show(recent.pace - target)
                offset = deadline(balance, left, recent.pace, Fraction())
                result["deadline"] = str(today + DAY * offset)
                if left > 7 and rate is not None:
                    delayed = recent.pace*7 + target*(left-7)
                    result["wait_cost"] = _usd(max(0, delayed-balance)*rate)

    if balance < 0:
        return finish("over", f"Already {show(-balance)} over.",
                      f"First over on {result['crossing']}. {method}",
                      "Check the source charges and contractual terms before acting.")
    threshold = f"{policy['threshold']}% threshold reached. " if reached else ""
    if balance == 0:
        threshold = "Budget exhausted. "
    if result["outlook_risk"] and (result["outlook_exact"] != result["projected_exact"]
                                   or result["outlook_crossing"] != result["crossing"]):
        return finish("projected", f"Outlook · {result['outlook']} at close, {result['outlook_excess']} over budget.",
                      f"{threshold}First over on {result['outlook_crossing']} under the outlook. {method}", action)
    if result["projected_risk"] and not result["outlook_risk"]:
        return finish("projected", f"Recent pace alone puts you {result['excess']} over.",
                      f"{threshold}Recent pace crosses on {result['crossing']}. "
                      f"The primary outlook stays within budget. {method}", action)
    if result["projected_risk"]:
        return finish("projected", f"Projected {result['excess']} over by cycle end.",
                      f"{threshold}First projected over on {result['crossing']}. {method}", action)
    if reached:
        return finish("threshold", threshold.strip(), actual + " " + method, action)
    if lag:
        return finish("watch", "Reporting behind. Refresh before relying on the forecast.", method, action)
    return finish("watch", "On track at the recent pace.", method, action)
