"""Matched local clocks. No release contributes before its simulated publication."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path

from enterprise.freshness import next_read
from enterprise.outbox import threads
from enterprise.watch_math import evaluate
from enterprise.watch_priority import transition
from evaluation.commitments90.verify import plans_for, validate, cases
from evaluation.reliability88.replay import START, terms, usd, breach, score
from evaluation.reliability88.verify import digest

DAY = timedelta(days=1)
ZERO = datetime.combine(START, datetime.min.time(), timezone.utc)


def replay(case, faster, catch_up):
    lag = case["releases"][0][0] - 1 if faster else 0
    releases = []
    for day, values in case["releases"]:
        minute = 1 + int(sha256(f"{case['id']}:{day}".encode()).hexdigest(), 16) % 1410
        assert len(values) <= day - lag
        releases.append((ZERO + (day-lag)*DAY + timedelta(minutes=minute), values))
    policy = dict(terms(case["limit"], 3), catch_up=catch_up, plans=plans_for(case))
    now = read = check = ZERO + DAY/2
    prior = dict(policy={}, result={}, active=False, acknowledged=False, peak=0)
    history, rows, delays = [], [], []
    index = reads = 0
    additions = []
    while index < len(releases):
        now = min(read, check)
        assert now < ZERO + 41*DAY
        changed = corrected = False
        if now == read:
            reads += 1
            while index < len(releases) and releases[index][0] <= now:
                index += 1
                changed = True
            if changed:
                at, values = releases[index-1]
                delays.append((now - at) // timedelta(minutes=1))
                if len(values) > len(rows):
                    additions.append(delays[-1])
                fresh = [[str(START + i*DAY), usd(v)] for i, v in enumerate(values)]
                corrected = fresh[:len(rows)] != rows
                rows = fresh
            read = next_read(policy, now, rows[-1][0] if rows else "")
        # In the worker an accepted import evaluates first and resets the budget timer.
        if changed or now == check:
            result = evaluate(policy, rows, now.date())
            if rows and len(rows) < min((now-ZERO).days, 30):
                assert result["status"] == "stale" and not result["outlook"]
            if changed or prior["result"] != result:
                state = transition(prior, policy, result, corrected)
                prior = dict(state, result=result, policy=policy, version=len(history)+1,
                             action="import" if changed else "scheduled", day=(now-ZERO).days)
                history.append(prior)
            check = now + DAY
    assert history[-1]["result"]["status"] == "closed"
    projected = [e for e in history if e["notice"] and e["result"]["status"] == "projected"]
    groups = threads(history[::-1])
    assert sorted(e["version"] for g in groups for e in g) == [e["version"] for e in history if e["notice"]]
    crossed = breach(case["truth"], case["limit"])
    return dict(outcome=score(crossed, [e["day"] for e in projected]),
                repeats=max(0, len(projected)-1), reads=reads, notices=sum(map(len, groups)),
                threads=len(groups), delays=delays, new_days_max=max(additions), superseded=len(releases)-len(delays))


def totals(rows):
    delays = sorted(d for row in rows for d in row["delays"])
    return dict(early=sum(r["outcome"] == "advance" for r in rows),
                investigations=sum(r["outcome"] == "investigate" for r in rows),
                p95_minutes=delays[(95*len(delays)-1)//100], max_minutes=max(delays),
                new_days_max=max(r["new_days_max"] for r in rows),
                **{k: sum(r[k] for r in rows) for k in ("reads", "notices", "repeats", "threads", "superseded")})


def run():
    panel = list(cases())
    for case in panel:
        validate(case)
    result = dict(histories=len(panel), overruns=sum(sum(c["truth"]) > c["limit"] for c in panel))
    assert (result["histories"], result["overruns"]) == (400, 219)
    for faster, name in enumerate(("original", "faster")):
        pairs = [[replay(case, faster, enabled) for enabled in (False, True)] for case in panel]
        before, after = map(totals, zip(*pairs))
        assert after["new_days_max"] < 15 and not after["superseded"]
        result[name] = dict(daily=before, catch_up=after, digest=digest(pairs),
                            lost=sum(a["outcome"] == "advance" and b["outcome"] != "advance" for a, b in pairs))
    return result


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions.")
    results = run()
    print(json.dumps(results, indent=2))
    if results != json.loads(Path(__file__).with_name("expected.json").read_text()):
        raise SystemExit("Investigate changed timing results.")
