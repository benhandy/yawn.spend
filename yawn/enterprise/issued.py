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
    primary_date, recent_date = result["outlook_crossing"], result["crossing"]
    predicted = min(filter(None, (primary_date, recent_date)), default="")
    path = ("outlook and recent pace" if primary_date == recent_date else
            "outlook" if predicted == primary_date else "recent pace")
    observed = tuple(Fraction(value) for _, value in event.snapshot["rows"])
    return dict(observed=observed, delayed=result.get("delayed", False), label=label, version=event.pk, at=at, through=result["through"],
                method=result["method"], outlook=outlook, recent=recent, limit=limit,
                over=outlook > limit, crossing=predicted, path=path)


def _outcome(issue, rows):
    close = sum(Fraction(value) for _, value in rows)
    crossing = _crossing(rows, issue["limit"])
    # The signed difference is the sum of two disjoint periods. Never
    # attribute a revision of observed inputs to later usage.
    observed = issue["observed"]
    deltas = [Fraction(rows[i][1]) - amount for i, amount in enumerate(observed)]
    correction = sum(deltas, Fraction())
    remaining = close - issue["outlook"] - correction
    return dict(close=close, error=abs(close - issue["outlook"]),
                revised_days=sum(bool(delta) for delta in deltas),
                correction=correction, remaining=remaining,
                pace_error=abs(close - issue["recent"]), crossing=crossing,
                classification=(("hit" if crossing else "false_alarm") if issue["over"]
                                else ("miss" if crossing else "clear")))


def _timing(notice, rows, label="notice"):
    crossing = _crossing(rows, notice["limit"])
    if not crossing:
        return f"No overrun at the {label} limit."
    days = (crossing - notice["at"].date()).days
    if days < 0:
        timing = f"{label} came {-days} UTC day{'s' if days != -1 else ''} later"
    elif days == 0:
        timing = f"{label} on the crossing date, order unknown"
    else:
        timing = f"{label} {days} UTC calendar day{'s' if days != 1 else ''} earlier"
    return f"First over on {crossing} · {timing}."


def cycle_history(events, state):
    """Keep annotations separate from material forecasts within this archive boundary."""
    events = events.filter(pk__lte=state["version"])
    boundary = events.filter(action="archive").order_by("-pk").values_list("pk", flat=True).first()
    events = events.filter(pk__gt=boundary or 0).order_by("pk")
    cycle = events.exclude(action__in=("note", "ack", "workload", "withdraw"))
    closes = cycle.filter(snapshot__result__status="closed")
    closed = closes.first()
    if closed:
        cycle = cycle.filter(pk__lt=closed.pk)
    # An estimate made after the last day is already over cannot earn advance warning.
    forecasts = cycle.filter(at__date__lte=state["policy"]["end"],
                             snapshot__result__status__in=("watch", "threshold", "projected"),
                             snapshot__result__has_key="outlook_exact").exclude(snapshot__result__outlook_exact="")
    return events, closes, closed, forecasts


def review(events, state, owner):
    """Caller provides a membership-checked workspace queryset and its locked revision."""
    if not state["policy"]:
        return {}
    events, closes, closed, forecasts = cycle_history(events, state)
    first = forecasts.first()
    if not first:
        return {}
    latest = forecasts.last()
    issues = [_issue(first, "First forecast")]
    if latest.pk != first.pk:
        issues.append(_issue(latest, "Last forecast before close" if closed else "Latest forecast"))
    # The first visible risk and the first owner interruption can be different
    # revisions. Compare each against its original budget, even after edits.
    signal = notice = None
    if owner:
        risk = forecasts.filter(snapshot__result__status="projected").first()
        signal = _issue(risk, "First projected risk") if risk else None
        event = forecasts.filter(snapshot__result__status="projected").exclude(snapshot__notice="").first()
        if event and event.snapshot.get("notice"):
            notice = _issue(event, "First local projection notice")
    comparisons = []
    assumption = None
    if closed and state["result"]["status"] == "closed":
        # Score the first saved scenario even if an owner later withdrew it.
        # Keep these hypothetical results out of forecast and notice counts.
        job = events.filter(pk__lt=closed.pk, action="workload",
                            snapshot__has_key="what_if").order_by("pk").first()
        if job:
            data = job.snapshot
            assumption = dict(reference=data["work"]["reference"], version=job.pk,
                              at=job.at.astimezone(timezone.utc), status=data["work"]["status"],
                              next=data["work"]["next"], exact=Fraction(data["what_if"]["exact"]),
                              original=Fraction(data["result"]["outlook_exact"]))
        original = closed.snapshot["rows"]
        changes = sum(Fraction(a[1]) != Fraction(b[1]) for a, b in zip(original, state["rows"], strict=True))
        statements = [("First close", closed.pk, original)]
        # A note, preference change or resume cannot take credit for a correction.
        revision = closes.filter(action="import", pk__gt=closed.pk).values_list("pk", flat=True).last()
        if revision:
            statements.append(("Revised close", revision, state["rows"]))
        for label, version, rows in statements:
            comparisons.append(dict(label=label, version=version, changes=changes,
                                    scores=[_outcome(issue, rows) for issue in issues],
                                    timing=_timing(notice, rows) if notice else "",
                                    signal_timing=_timing(signal, rows, "projection") if signal else ""))
    return dict(issues=issues, comparisons=comparisons, assumption=assumption, owner=owner, notice=notice, signal=signal,
                kind=state["policy"]["kind"])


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

    def signed(value):
        sign = "−" if value < 0 else "+" if value else ""
        return sign + show(abs(value))

    def stamp(issue):
        lag = " · reporting behind at issue" if issue.get("delayed") else ""
        return f"{issue['at']:%Y-%m-%d %H:%M} UTC · revision {issue['version']}{lag}"

    issues, comparisons = review["issues"], review["comparisons"]
    blocks = []
    for issue in issues:
        lines = [f"{stamp(issue)} · {show(sum(issue['observed']))} recorded through {issue['through']}",
                 f"{issue['method']} · recent pace {show(issue['recent'])} · limit {show(issue['limit'])}"]
        if issue["crossing"]:
            lines.append(f"Earliest projected crossing on {issue['crossing']} · {issue['path']}.")
        blocks.append((f"{issue['label']} · outlook {show(issue['outlook'])}", lines))

    summary = "Waiting for complete daily totals."
    if comparisons:
        error = comparisons[0]["scores"][0]["error"]
        summary = f"First outlook error · {show(error)}." if error else "First outlook matched the recorded close."
    if len(comparisons) == 2:
        before, after = [show(c["scores"][0]["error"]) for c in comparisons]
        changes = comparisons[-1]["changes"]
        summary = (f"First outlook error · {before} → {after} · {changes} revised day{'s' if changes != 1 else ''}."
                   if changes else "The latest daily amounts match the first close again.")

    if signal := review.get("signal"):
        blocks.append((signal["label"], [stamp(signal),
                       f"Limit {show(signal['limit'])} · projected crossing {signal['crossing']} · {signal['path']}."]))
    if review["owner"]:
        notice = review["notice"]
        if notice:
            blocks.append((notice["label"], [stamp(notice),
                           f"Limit {show(notice['limit'])} · projected crossing {notice['crossing']} · {notice['path']}. "
                           "Local record only. Delivery and action are unknown."]))
        else:
            blocks.append(("No local projection notice recorded",
                           ["The monitor can show risk without interrupting the owner. Threshold notices are separate."]))

    for comparison in comparisons:
        scores = comparison["scores"]
        lines = [f"Revision {comparison['version']}"]
        for issue, score in zip(issues, scores, strict=True):
            lines.append(f"{issue['label']} · limit {show(issue['limit'])}. {_VERDICTS[score['classification']]}. "
                         f"Absolute error · outlook {show(score['error'])}, recent pace {show(score['pace_error'])}.")
            if score["revised_days"]:
                lines.append(f"Close minus outlook · {signed(score['correction'])} from corrections through "
                             f"{issue['through']}, {signed(score['remaining'])} from later days versus forecast.")
        if job := review.get("assumption"):
            actual = scores[0]["close"]
            premise = f"one rerun on {job['next']}" if job["next"] else "no rerun"
            lines.append(f"First workload comparison · {job['reference']} · {premise} · {stamp(job)}. "
                         f"Conditional close {show(job['exact'])}, absolute error {show(abs(actual-job['exact']))}. "
                         f"At that check the outlook was {show(job['original'])}, "
                         f"absolute error {show(abs(actual-job['original']))}. "
                         "This comparison cannot establish whether the job ran.")
        if comparison.get("signal_timing"):
            lines.append("First projected risk · " + comparison["signal_timing"])
        if comparison["timing"]:
            lines.append("Local notice · " + comparison["timing"])
        elif review["owner"] and scores[0]["crossing"]:
            lines.append(f"Over the first forecast limit on {scores[0]['crossing']}. No advance projection notice recorded.")
        blocks.append((f"{comparison['label']} · {show(scores[0]['close'])}", lines))
    return dict(summary=summary, blocks=blocks,
                note="Only forecasts issued while within budget and before close are scored, using their original limits. "
                     "A correct close prediction can still be late. "
                     "Exact amounts determine the result. Corrections can change the close. "
                     "A difference alone cannot establish savings.")
