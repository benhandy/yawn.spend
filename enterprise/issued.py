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


_VERDICTS = {
    "hit": "Projected over and closed over",
    "false_alarm": "Projected over but closed within budget",
    "miss": "Projected within budget but closed over",
    "clear": "Projected and closed within budget",
}


def describe(review):
    """Use the same rounded display and exact classifications in HTML and text."""
    if not review:
        return {}

    def show(amount):
        return _amount(amount, review["kind"])

    def stamp(issue):
        return f"{issue['at']:%Y-%m-%d %H:%M} UTC · revision {issue['version']}"

    issues, comparisons = review["issues"], review["comparisons"]
    blocks = []
    for issue in issues:
        lines = [f"{stamp(issue)} · usage through {issue['through']}",
                 f"{issue['method']} · recent pace {show(issue['recent'])} · limit {show(issue['limit'])}"]
        if issue["crossing"]:
            lines.append(f"Earliest projected crossing on {issue['crossing']} across outlook and recent pace.")
        blocks.append((f"{issue['label']} · outlook {show(issue['outlook'])}", lines))

    summary = "Waiting for complete daily totals."
    if comparisons:
        summary = "First outlook missed by " + show(comparisons[0]["scores"][0]["error"]) + "."
    if len(comparisons) == 2:
        before, after = [show(c["scores"][0]["error"]) for c in comparisons]
        changes = comparisons[-1]["changes"]
        summary = f"First outlook error · {before} → {after} after corrections to {changes} day{'s' if changes != 1 else ''}."

    if review["owner"]:
        notice = review["notice"]
        if notice:
            blocks.append((notice["label"], [stamp(notice),
                           f"Limit {show(notice['limit'])} · projected crossing {notice['crossing']}. "
                           "Local record only. Delivery and action are unknown."]))
        else:
            blocks.append(("No local projection notice recorded",
                           ["The monitor can show risk without interrupting the owner. Threshold notices are separate."]))

    for comparison in comparisons:
        scores = comparison["scores"]
        lines = [f"Revision {comparison['version']}"]
        for issue, score in zip(issues, scores, strict=True):
            lines.append(f"{issue['label']} · {_VERDICTS[score['classification']]} at {show(issue['limit'])}. "
                         f"Absolute error · outlook {show(score['error'])}, recent pace {show(score['pace_error'])}.")
        if comparison["timing"]:
            lines.append("Local notice · " + comparison["timing"])
        blocks.append((f"{comparison['label']} · {show(scores[0]['close'])}", lines))
    return dict(summary=summary, blocks=blocks,
                note="Each outlook is compared with its own budget as issued. "
                     "Exact amounts determine the result. Corrections can change the close. "
                     "A difference alone cannot establish savings.")
