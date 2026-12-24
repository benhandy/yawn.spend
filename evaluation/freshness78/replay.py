"""Fictional UTC billing laboratory. Run with python -m evaluation.freshness78.replay."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from itertools import accumulate
import json

from enterprise import freshness, watch_math, watch_priority

START = datetime(2028, 2, 20, tzinfo=timezone.utc)
DAY, HOUR = timedelta(days=1), timedelta(hours=1)
LIMIT = 1000
PATHS = {
    "step": [20]*7 + [100]*14,
    "shock": [20]*14 + [800] + [20]*6,
}
DELAYS = (0, 1, 6, 12, 24, 48, 72, 168)
CASES = (*DELAYS, "variable", "weekend", "gap", "backfill", "reordered", "correction",
         "worker", "interruption", "unchanged", "rate-limit", "permissions", "incomplete-pages")


def release(case, day):
    """When a day's amount can first appear. A gap prevents full prefix publication."""
    close = START + day*DAY
    if isinstance(case, int):
        return close + case*HOUR
    if case == "variable":
        return close + (1, 6, 12, 30, 48)[day % 5]*HOUR
    if case == "weekend" and close.weekday() >= 5:
        return close + (7-close.weekday())*DAY + 6*HOUR
    if day == 8:
        if case == "gap":
            return None
        if case == "backfill":
            return close + 8*DAY
        if case == "reordered":
            return close + 30*HOUR
    return close


def replay(path, case, tolerance=0):
    amounts = PATHS[path]
    cumulative = list(accumulate(amounts))
    # Ground truth is used only for scoring, never to choose a forecast or cutoff.
    crossing = next(i for i, value in enumerate(cumulative) if value > LIMIT)
    deadline = START + crossing*DAY  # last safe boundary before crossing-day charges
    policy = dict(start=str(START.date()), end=str((START+(len(amounts)-1)*DAY).date()),
                  scope="Fictional", limit=str(LIMIT), kind="USD", threshold=95, freshness=tolerance)
    available = [release(case, i+1) for i in range(len(amounts))]
    rows, history = [], Counter()
    warning = first_over = first_read = accepted = None
    latest_read = signal = None
    previous = dict(result={}, active=False, peak=0, policy=policy, acknowledged=False)
    # Six-hourly polling offset by one hour. Continue after close for late corrections.
    for hour in range(25, (len(amounts)+9)*24, 6):
        now = START + hour*HOUR
        outage = 8*24 <= hour < 16*24
        if outage and case in ("worker", "interruption", "rate-limit", "permissions", "incomplete-pages"):
            history[case] += 1
            continue
        visible = [i for i, at in enumerate(available) if at and at <= now]
        if case == "unchanged" and outage:
            visible = visible[:7]
        complete = visible == list(range(len(visible)))
        snapshot = [[str((START+i*DAY).date()), str(amounts[i])] for i in visible]
        if case == "correction" and outage:
            for row in snapshot[7:]:
                row[1] = "20"
        if not complete:
            history["held"] += 1
            continue
        corrected = snapshot[:len(rows)] != rows
        if snapshot == rows:
            history["duplicate"] += 1
        else:
            latest_read = now
            if len(snapshot) >= 8 and first_read is None:
                first_read = now
            if corrected:
                # Owner independently confirms the replacement two hours after discovery.
                now += 2*HOUR
                history["corrected"] += 1
            rows = snapshot
            accepted = now
        state = dict(rows=rows, policy=policy)
        status = freshness.describe(state, {}, now)
        history[status["status"]] += 1
        result = watch_math.evaluate(policy, rows, now.date())
        changed = previous["result"] != result or corrected
        if changed:
            previous = watch_priority.transition(previous, policy, result, corrected) | dict(policy=policy, result=result)
        if sum(int(row[1]) for row in rows) > LIMIT and first_over is None:
            first_over = now
        if result["status"] == "projected" and warning is None:
            signal = signal or now
            if not changed or not previous["notice"]:
                continue
            through = len(rows)
            published = max(available[:through])
            if case == "correction" and history["corrected"]:
                published = max(published, START+16*DAY)
            warning = dict(cutoff=status["cutoff"], lag=status["lag"], available=published,
                           read=latest_read, accepted=accepted, evaluated=now,
                           coverage_age_hours=(now-(START+through*DAY)) // HOUR)
    timely = bool(warning and warning["evaluated"] <= deadline)
    # Exclude the partially elapsed day. Dollar exposure is future full days only.
    future = (warning["evaluated"]-START + DAY-timedelta(microseconds=1)) // DAY if warning else len(amounts)
    return dict(path=path, delivery=case, tolerance=tolerance, day8_available=available[7],
                day8_first_valid_read=first_read, crossing_day=deadline.date(), first_projection=signal, warning=warning,
                projection_lead_hours=(deadline-signal) // HOUR if signal else None,
                lead_hours=(deadline-warning["evaluated"]) // HOUR if warning else None,
                first_observed_over=first_over, timely=timely, remaining_full_days_usd=sum(amounts[future:]),
                actual_excess_usd=cumulative[-1]-LIMIT, polls=dict(history))


def panel():
    for path in PATHS:
        baseline = replay(path, 0)
        for case in CASES:
            for tolerance in (0, 2):
                trial = replay(path, case, tolerance)
                cause = ("timely" if trial["timely"] else
                         "deferred" if (trial["projection_lead_hours"] or 0) > 0 else
                         "delivery_or_freshness" if baseline["timely"] else "no_timely_baseline_signal")
                yield trial | dict(outcome=cause)


if __name__ == "__main__":
    results = list(panel())
    print(json.dumps(dict(synthetic=True, outcomes=Counter(r["outcome"] for r in results),
                          trials=results), default=str, indent=2))
