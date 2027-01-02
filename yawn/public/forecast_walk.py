"""A decision before the close. Only fictional, fully closed UTC days."""
from datetime import date, timedelta
from fractions import Fraction
from itertools import accumulate

from enterprise.pace_review import explain
from enterprise.watch_math import evaluate, _usd
from enterprise.watch_priority import transition

# Review cutoff, actual provider reference percentage, synthetic ledger.
CASES = [
    (17, 90, [2400] * 10 + [9200] * 20),
    (7, 90, [10500] * 3 + [6000] * 27),
    (14, 90, [4500] * 7 + [8000] * 7 + [4200] * 16),
    (14, 90, [4500] * 7 + [8000] * 23),
    (25, 70, [5600] * 27 + [31000] * 3),
    (21, 95, [4000] * 29 + [80000]),
]
LIMIT = 180000


def review(cutoff, threshold, daily):
    start = date(2026, 4, 1)
    policy = dict(scope="Northstar", kind="USD", start=str(start), end="2026-04-30",
                  limit=str(LIMIT), threshold=95, freshness=0)
    old = dict(policy={}, result={}, active=False, peak=0, acknowledged=False)
    rows, first = [], {}
    for i, total in enumerate(accumulate(daily), 1):
        today = start + timedelta(days=i)
        rows.append([str(today - timedelta(days=1)), str(daily[i - 1])])
        result = evaluate(policy, rows, today)
        old = transition(old, policy, result) | dict(result=result, policy=policy)
        if total * 100 >= threshold * LIMIT:
            first.setdefault("Provider", i)
        if i >= 3 and total * len(daily) >= LIMIT * i:
            first.setdefault("Spreadsheet", i)
        if old["actionable"] and result["status"] in {"over", "projected", "threshold"}:
            first.setdefault("Workspace", i)
        if i == cutoff:
            comparison = explain(old | dict(rows=rows), dict(status="current", cutoff=rows[-1][0]))
            snapshot = dict(used=result["used"], priority=old["priority"],
                            recorded=daily[:i], through=i, threshold=threshold,
                            signals=list(first), rationale=old["rationale"],
                            sheet=comparison["sheet"], outlook=comparison["outlook"],
                            message=comparison["message"], method=comparison["method"])
            sheet = Fraction(total * len(daily), i)
            outlook = Fraction(result["outlook_exact"])
    crossing = next((i for i, value in enumerate(accumulate(daily)) if value > LIMIT), None)
    return dict(snapshot=snapshot, daily=daily, close=result["used"], summary=result["headline"],
                crossing=crossing, first=first, sheetError=_usd(abs(sheet - total)),
                outlookError=_usd(abs(outlook - total)))


def stories():
    return [review(*case) for case in CASES]
