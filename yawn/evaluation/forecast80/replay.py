"""One daily decision per accepted UTC prefix. Never pass ground truth to forecasters."""
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, time, timedelta
from fractions import Fraction as F
from itertools import accumulate
from statistics import median

from enterprise.freshness import describe
from enterprise.watch_math import evaluate
from enterprise.watch_priority import transition
from evaluation.challenger80 import predict
from generate import DAY

SIMPLE = ("pace", "last3", "last7", "last14", "adaptive", "sheet")
LEVELS = (50, 75, 80, 90, 95, 100)


def controls(rows, length, budget, history):
    n, total = len(rows), sum(rows)
    left = length - n
    pace = F(total * length, n)
    trailing = [total + F(sum(rows[-w:])*left, min(n, w)) for w in (3, 7, 14)]
    adaptive = (pace + trailing[1])/2
    # Excel pattern: median of cycle, recent week and a repeated week.
    weekly = total + sum(rows[-7:][i % 7] for i in range(left)) if n >= 7 else pace
    sheet = median((pace, trailing[1], weekly))
    historical = total + F(sum(history[n:])*total, sum(history[:n])) if sum(history[:n]) else pace
    estimates = dict(zip(SIMPLE, (pace, *trailing, adaptive, sheet), strict=True))
    estimates["historical"] = median((historical, sheet, adaptive))
    return {name: (F(v), v >= budget) for name, v in estimates.items()}


def usd(value):
    return f"{value//100}.{value%100:02}"


def snapshot(c, day, prompt=False):
    accepted = []
    # Service interruptions prevent updates even if the source is healthy.
    poll = day
    while not prompt and poll in c["outage"]:
        poll -= 1
    for i, published in enumerate(c["published"]):
        if i >= day or (not prompt and published + 30 > poll*DAY + 210):
            break
        amount = c["ledger"][i]
        if i == c["correction"] and poll < i+4:
            amount //= 2
        accepted.append(amount)
    return tuple(accepted)


def replay(args):
    c, truth, names = args
    size, cap = c["size"], c["budget"]
    start = date.fromisoformat(c["start"])
    dates = [str(start + timedelta(days=i)) for i in range(size)]
    lead = (c["hours"]+23)//24
    policy = dict(start=dates[0], end=dates[-1], scope="fictional", kind="USD", rate="",
                  limit=usd(cap), threshold=c["threshold"], freshness=0, lead_days=lead)
    first, repeats, checks, forecasts, daily = {}, Counter(), Counter(), [], Counter()
    old = dict(result={}, rows=[], policy={}, active=False, acknowledged=False, peak=0)
    crossing = truth["crossing"]
    stop = crossing or size*DAY
    assert truth["id"] == c["id"] and truth["total"] == sum(c["ledger"])
    assert crossing == next((t for t, v in zip(c["occurrence"], accumulate(c["ledger"])) if v > cap), None)
    assert not (crossing and c["hard"])
    levels = {str(v): v for v in LEVELS} | {"configured": c["threshold"]}
    for t, v in zip(c["occurrence"], accumulate(c["ledger"])):
        for name, level in levels.items():
            if v*100 >= level*cap:
                first.setdefault("fast"+name, t+10)
    previous = set()
    for day in range(1, size+2):
        today = start + timedelta(days=day)
        now = day*DAY + 240
        rows = snapshot(c, day)
        n, total = len(rows), sum(rows)
        fresh = n == day < size
        observed = fresh and total*100 >= c["threshold"]*cap
        inputs = [[dates[i], usd(v)] for i, v in enumerate(rows)]
        info = describe(dict(policy=policy, rows=inputs), {}, datetime.combine(today, time(4), UTC))
        checks["snapshots"] += 1
        assert info["current"] == fresh and info["lag"] == min(day, size)-n
        assert info["status"] == ("waiting" if not n else "closed" if n == size else
                                  "current" if fresh else "stale")
        corrected = inputs[:len(old["rows"])] != old["rows"]
        checks["corrected"] += corrected
        result = evaluate(policy, inputs, today)
        same = old["rows"] == inputs and old["result"] == result
        state = dict(old, notice="") if same else transition(old, policy, result, corrected)
        old = dict(state, policy=policy, rows=inputs, result=result)
        active = result["status"] in ("projected", "threshold", "over") and state["actionable"]
        if day == c["duplicate"]:
            # Exact duplicate observations are dropped on identity, before routing.
            assert snapshot(c, day) == rows
            checks["duplicates_dropped"] += 1
        assert result["reached"] == (total*100 >= c["threshold"]*cap)
        assert result["exhausted"] == (total >= cap)
        if total > cap:
            assert result["crossing"] == dates[next(i for i, v in enumerate(accumulate(rows)) if v > cap)]
            if fresh:
                checks["fresh_breach"] += 1
                assert observed and active and result["status"] == "over"
        if not fresh:
            assert not result["projected_exact"] and not active
        if n == size:
            assert result["status"] == "closed" and total == truth["total"]
            break
        if now >= stop:
            continue
        checks["days"] += 1
        checks["no_current"] += not fresh
        checks["pressure"] += (fresh and n >= 7 and total*size*10 >= 11*cap*n
                               and now + c["delivery"] + c["hours"]*60 < stop)
        if n >= 3 and total*size >= cap*n:
            first.setdefault("unrestricted", now)
        if fresh:
            for key, level in levels.items():
                if total*100 >= level*cap:
                    first.setdefault("native"+key, now)
        action = {"production": active}
        for key in (*SIMPLE, "historical", *names):
            action[key] = observed
        data = {}
        if fresh and n >= 3:
            data = controls(rows, size, cap, c["history"])
            data.update({k: predict(k, rows, size, cap, lead) for k in names})
            for key, (v, flag) in data.items():
                assert (isinstance(v, F) and v >= total or v is None) and type(flag) is bool
                assert not flag or v is not None
                action[key] |= flag
                if flag:
                    first.setdefault("only/"+key, now)
                if observed or v is not None and v >= cap:
                    first.setdefault("raw/"+key, now)
            if result["status"] == "projected" or observed:
                first.setdefault("raw/production", now)
            value = F(result["outlook_exact"] or result["projected_exact"])*100
            data["production"] = (value, active)
            interval = [F(s["exact"])*100 for s in result["scenarios"]]
            forecasts.append((day, {k: v for k, (v, _) in data.items()}, min(interval), max(interval)))
        for minimum in (1, 2, 3, 5, 7, 10, 14, (size+1)//2, size-7):
            if observed or fresh and n >= minimum and total*size >= cap*n:
                first.setdefault("minimum"+str(minimum), now)
        for stage, minimum in (("half", (size+1)//2), ("week", size-7)):
            if observed or fresh and n >= minimum and total*size >= cap*n:
                first.setdefault(stage, now)
        # Remove feed delay only. Retain corrections, policy and decision clock.
        timely = snapshot(c, day, True)
        if day < size:
            for k in ("pace", *names):
                flagged = sum(timely)*100 >= c["threshold"]*cap
                if day >= 3:
                    flagged |= (sum(timely)*size >= day*cap if k == "pace" else
                                predict(k, timely, size, cap, lead)[1])
                if flagged:
                    first.setdefault("prompt/"+k, now)
        for k, flag in action.items():
            if not flag:
                continue
            daily[k] += 1
            notify = bool(state["notice"]) if k == "production" else (
                k not in previous or corrected or observed and "threshold" not in previous
                or total >= cap and "exhausted" not in previous)
            if notify:
                repeats[k] += 1
            first.setdefault(k, now)
            if today.weekday() < 5 and day != c["miss"]:
                first.setdefault("office/"+k, day*DAY + 60*c["office"])
                if today.weekday() in (0, 2, 4):
                    first.setdefault("mwf/"+k, day*DAY + 60*c["office"])
        previous = {k for k, flag in action.items() if flag}
        if observed:
            previous.add("threshold")
        if fresh and total >= cap:
            previous.add("exhausted")
    return dict(c=c, truth=truth, stop=stop, first=first, daily=daily, checks=checks,
                repeats=repeats, forecasts=forecasts)
