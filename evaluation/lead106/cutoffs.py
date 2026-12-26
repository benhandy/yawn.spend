"""Exact USD cents copied from the two locked April panels with known outcomes."""
from collections import Counter
from datetime import date, timedelta
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from enterprise.watch_math import evaluate
from enterprise.watch_priority import transition
from evaluation.reliability88.replay import usd, breach, terms

START = date(2026, 4, 1)
SOURCE = Path(__file__).with_name("cutoffs.json")


def inspect(case):
    days, limit = case["days"], case["limit"]
    if sum(days) > limit:
        return None  # Already over. Cannot issue an advance warning.
    n = len(days)
    policy = dict(terms(limit, 3), start=str(START), end="2026-04-30")
    empty = dict(policy=policy, result={}, active=False, acknowledged=False, peak=0)
    observed = [[str(START + timedelta(days=i)), usd(v)] for i, v in enumerate(days)]
    today = START + timedelta(days=n)
    result = evaluate(policy, observed, today)
    state = transition(empty, policy, result)
    risk = result["status"] == "projected"
    alert = bool(risk and state["notice"])
    cause = ("Notice issued" if alert else "Quiet projection" if risk else
             "Alternative only" if result["adverse_risk"] else "No path over")
    # Only after freezing the decision, reconstruct the original scoring tail.
    each, last = divmod(case["close"] - sum(days), 30 - n)
    assert each >= 0
    full = days + [each] * (30-n)
    full[-1] += last
    cross = breach(full, limit)
    outcome = ("hit" if alert else "miss") if cross is not None else ("false alarm" if alert else "clear")
    history = []
    old = empty
    rows = []
    for i, value in enumerate(full, 1):
        rows.append([str(START + timedelta(days=i-1)), usd(value)])
        snapshot = evaluate(policy, rows, START + timedelta(days=i))
        step = transition(old, policy, snapshot)
        old = dict(step, policy=policy, result=snapshot, rows=rows.copy())
        history.append(dict(day=i, recorded=sum(full[:i]), selected=snapshot["outlook_exact"],
                            pace=snapshot["projected_exact"], status=snapshot["status"],
                            crossing=snapshot["outlook_crossing"], recent_crossing=snapshot["crossing"],
                            notice=bool(step["notice"] and snapshot["status"] == "projected"),
                            reason=step["rationale"], method=snapshot["method"]))
    assert history[n-1]["selected"] == result["outlook_exact"]
    assert Fraction(result["projected_exact"]) * 100 == sum(days) + Fraction(sum(days[-7:])*(30-n), 7)
    return dict(case, n=n, outcome=outcome, cause=cause, reason=state["rationale"],
                upper=result["upper"], agreement=result["projected_risk"] == result["outlook_risk"],
                history=history, crossing=cross, lead=cross-n if cross is not None else None,
                prior_signal=next((e["day"] for e in history[:n] if e["status"] == "projected"), None),
                first_daily=next((e["day"] for e in history if e["notice"]), None))


def run():
    raw = SOURCE.read_bytes()
    assert sha256(raw).hexdigest() == "f643c39edd0e94e18836b61621c10796add286e02323789e63e12cc4006eea17"
    cases = json.loads(raw)
    rows = [x for case in cases if (x := inspect(case))]
    assert len(cases) == 148 and len(rows) == 138
    assert Counter(x["outcome"] for x in rows) == {"hit": 34, "miss": 60, "false alarm": 9, "clear": 35}
    return rows


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":")))
