"""Replay only the published #78 validation split. No holdout or live input."""
from collections import Counter
from datetime import date, timedelta

from enterprise.watch_math import evaluate
from enterprise.watch_priority import transition
from evaluation.validation78.generate78 import FAMILIES, case, snapshots, truth


def usd(cents):
    return f"{cents // 100}.{cents % 100:02}"


def first_notice(record, breach, lead):
    start = date.fromisoformat(record["start"])
    dates = [str(start + timedelta(days=i)) for i in range(len(record["cents"]))]
    policy = dict(start=dates[0], end=dates[-1], scope="test", kind="USD", freshness=0,
                  threshold=record["threshold"], limit=usd(record["cap"]), lead_days=lead)
    old = dict(result={}, policy={}, rows=[], active=False, acknowledged=False, peak=0)
    for day, shown in snapshots(record):
        # A release on day n is at the start of UTC day n+1. Limit scoring to
        # pre-breach snapshots, including the start of the actual crossing day.
        if day >= (breach or len(dates)):
            break
        rows = [[d, usd(v)] for d, v in zip(dates, shown)]
        result = evaluate(policy, rows, start + timedelta(days=day))
        corrected = rows[:len(old["rows"])] != old["rows"]
        state = transition(old, policy, result, corrected)
        if result["status"] in ("projected", "threshold", "over") and state["actionable"] and state["notice"]:
            return day
        old = dict(state, policy=policy, result=result, rows=rows)
    return None


def replay():
    counts = Counter(earlier=0, lost=0)
    for i in range(48):
        for family in FAMILIES:
            record = case(19283232, i, family, date(2027, 1, 1))
            breach = truth(record)["breach"]
            counts["over" if breach else "within"] += 1
            previous = first_notice(record, breach, 3)
            proposed = first_notice(record, breach, 7)
            for lead, day in ((3, previous), (7, proposed)):
                if day is not None:
                    counts[lead, "hit" if breach else "false"] += 1
                    if breach and breach - 1 - day >= 7:
                        counts[lead, "seven_days"] += 1
            if previous is not None and proposed is None:
                counts["lost"] += 1
            if breach and previous is not None and proposed is not None and proposed < previous:
                counts["earlier"] += 1
    return counts


if __name__ == "__main__":
    print(replay())
