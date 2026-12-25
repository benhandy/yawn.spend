"""Read frozen cycle-end estimates, never fit a model to corrected inputs."""
from datetime import date, timezone
from fractions import Fraction

from .forecast_evidence import _amount


def _crossing(rows, limit):
    total = Fraction()
    for day, value in rows:
        total += Fraction(value)
        if total > limit:
            return date.fromisoformat(day)
    return None


def _issue(event, label):
    result, policy = event.snapshot["result"], event.snapshot["policy"]
    at = event.at.astimezone(timezone.utc)
    limit = Fraction(policy["limit"])
    outlook = Fraction(result["outlook_exact"])
    recent = Fraction(result["projected_exact"])
    predicted = min(filter(None, (result["outlook_crossing"], result["crossing"])), default="")
    return dict(label=label, version=event.pk, at=at, through=result["through"],
                method=result["method"], outlook=outlook, recent=recent, limit=limit,
                over=outlook > limit, crossing=predicted)


def _outcome(issue, rows):
    close = sum(Fraction(value) for _, value in rows)
    crossing = _crossing(rows, issue["limit"])
    return dict(close=close, error=abs(close - issue["outlook"]),
                pace_error=abs(close - issue["recent"]), crossing=crossing,
                classification=(("hit" if crossing else "false_alarm") if issue["over"]
                                else ("miss" if crossing else "clear")))


def _timing(notice, rows):
    crossing = _crossing(rows, notice["limit"])
    if not crossing:
        return "No overrun at the notice limit."
    days = (crossing - notice["at"].date()).days
    if days < 0:
        timing = f"notice came {-days} UTC day{'s' if days != -1 else ''} later"
    elif days == 0:
        timing = "notice on the crossing date, order unknown"
    else:
        timing = f"notice {days} UTC calendar day{'s' if days != 1 else ''} earlier"
    return f"First over on {crossing} · {timing}."


def review(events, state, owner):
    """Caller provides a membership-checked workspace queryset and its locked revision."""
    if not state["policy"]:
        return {}
    events = events.filter(pk__lte=state["version"])
    boundary = events.filter(action="archive").order_by("-pk").values_list("pk", flat=True).first()
    cycle = events.filter(pk__gt=boundary or 0).exclude(action__in=("note", "ack")).order_by("pk")
    closed = cycle.filter(snapshot__result__status="closed").first()
    if closed:
        cycle = cycle.filter(pk__lt=closed.pk)
    # An estimate made after the last day is already over cannot earn advance warning.
    forecasts = cycle.filter(at__date__lte=state["policy"]["end"],
                             snapshot__result__status__in=("watch", "threshold", "projected"),
                             snapshot__result__has_key="outlook_exact").exclude(snapshot__result__outlook_exact="")
    first = forecasts.first()
    if not first:
        return {}
    latest = forecasts.last()
    issues = [_issue(first, "First forecast")]
    if latest.pk != first.pk:
        issues.append(_issue(latest, "Last forecast before close" if closed else "Latest forecast"))
    notice = None
    if owner:
        event = forecasts.filter(snapshot__result__status="projected").exclude(snapshot__notice="").first()
        if event and event.snapshot.get("notice"):
            notice = _issue(event, "First local projection notice")
    comparisons = []
    if closed and state["result"]["status"] == "closed":
        original = closed.snapshot["rows"]
        changes = sum(Fraction(a[1]) != Fraction(b[1]) for a, b in zip(original, state["rows"], strict=True))
        for label, version, rows in [("First close", closed.pk, original),
                                     ("Revised close", state["version"], state["rows"])]:
            if label == "Revised close" and not changes:
                continue
            comparisons.append(dict(label=label, version=version, changes=changes,
                                    scores=[_outcome(issue, rows) for issue in issues],
                                    timing=_timing(notice, rows) if notice else ""))
    return dict(issues=issues, comparisons=comparisons, owner=owner, notice=notice,
                kind=state["policy"]["kind"], limit=Fraction(state["policy"]["limit"]))
