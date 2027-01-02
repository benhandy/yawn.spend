"""One process per frozen application revision. No future rows in calls."""
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, time, timedelta
from fractions import Fraction
from itertools import accumulate
from pathlib import Path
from statistics import median

from generate import DAY, snapshots

WINDOWS = (0, 1, 6, 12, 24, 48, 72, 120, 168, 240, 336)
LEVELS = (50, 75, 80, 90, 95, 100)


def usd(cents):
    return f"{cents // 100}.{cents % 100:02}"


def references(case, shown):
    for level in LEVELS:
        if sum(shown) * 100 >= level * case["cap"]:
            yield str(level)
    if sum(shown) * 100 >= case["threshold"] * case["cap"]:
        yield "configured"
    if len(shown) >= 3 and sum(shown) * len(case["ledger"]) >= case["cap"] * len(shown):
        yield "pace100"


def replay(case, truth, candidate):
    from enterprise.freshness import describe
    from enterprise.watch import _transition
    from enterprise.watch_math import evaluate

    start = date.fromisoformat(case["start"])
    dates = [str(start + timedelta(days=i)) for i in range(len(case["ledger"]))]
    size = len(dates)
    cap = case["cap"]
    threshold = case["threshold"]
    policy = dict(start=dates[0], end=dates[-1], scope="test", kind="USD",
                  limit=usd(cap), threshold=threshold, freshness=0, paused=False, rate="")
    if candidate:
        policy["lead_days"] = (case["hours"] + 23) // 24
    old = dict(result={}, rows=[], policy={}, active=False, acknowledged=False, peak=0)
    first, counts, errors = {}, Counter(), []
    previous = last = None
    crossing = truth["crossing"]
    stop = crossing or size * DAY
    for i, minute in enumerate(case["occurrence"]):
        for key in references(case, case["ledger"][:i+1]):
            if key != "pace100":
                first.setdefault("early_" + key, minute + 10)
    for now, shown in snapshots(case):
        day = now // DAY
        today = start + timedelta(days=day)
        n = len(shown)
        used = sum(shown)
        lag = min(day, size) - n
        rows = [[dates[i], usd(v)] for i, v in enumerate(shown)]
        corrected = rows[:len(old["rows"])] != old["rows"]
        duplicate = last == now
        last = now
        counts["duplicates"] += duplicate
        counts["corrections"] += corrected
        counts["snapshots"] += 1
        counts["missing_days"] += lag > 0 and not duplicate
        info = describe(dict(policy=policy, rows=rows), {}, datetime.combine(today, time(4), UTC))
        status = "waiting" if not n else "closed" if n == size else "stale" if lag else "current"
        counts["freshness_errors"] += (
            info["lag"] != lag or info["status"] != status
            or info["cutoff"] != (dates[n-1] if n else "")
            or info["current"] != (status == "current")
        )
        notice = action = visible = False
        forecast = None
        if n:
            result = evaluate(policy.copy(), rows, today)
            same = old["rows"] == rows and old["result"] == result
            state = dict(old, notice="") if same else _transition(old, policy, result, corrected)
            old = dict(state, policy=policy, rows=rows, result=result)
            status = result["status"]
            visible = status in ("projected", "threshold", "over")
            action = visible and state["actionable"]
            notice = action and bool(state["notice"])
            counts["notices"] += bool(state["notice"])
            counts["action_notices"] += notice
            counts["duplicate_actions"] += duplicate and notice
            counts["threshold_hits"] += used * 100 >= threshold * cap
            counts["threshold_errors"] += result["reached"] != (used * 100 >= threshold * cap)
            counts["exhaustion_errors"] += result["exhausted"] != (used >= cap)
            counts["breaches"] += used > cap
            if used > cap:
                i = next(i for i, total in enumerate(accumulate(shown)) if total > cap)
                counts["crossing_errors"] += result["crossing"] != dates[i]
            if not lag and n < size and used > cap:
                counts["fresh_open_breaches"] += 1
                counts["suppressed"] += status != "over" or not action
            counts["delayed_projection"] += lag > 0 and status == "projected"
            if n == size:
                counts["close_errors"] += status != "closed" or used != truth["total"]
            if n >= 3 and not lag and n < size and used <= cap:
                forecast = Fraction(result["outlook_exact"] or result["projected_exact"]) * 100
                first.setdefault("forecast", now)
            for key in references(case, shown):
                first.setdefault("equal_" + key, now)
            for key, value in (("visible", visible), ("action", action), ("notice", notice)):
                if value:
                    first.setdefault(key, now)
        if duplicate or now >= stop:
            continue
        counts["days"] += 1
        counts["abstentions"] += forecast is None
        counts["pressure"] += (n >= 7 and not lag and stop-now >= 3*DAY
                               and used * size * 10 >= cap * day * 11)
        counts["action_days"] += bool(action)
        counts["visible_days"] += bool(visible)
        counts["notice_days"] += bool(notice)
        if forecast is not None:
            errors.append((forecast - truth["total"], None if previous is None else abs(forecast-previous)))
        previous = forecast
    assert truth["total"] == sum(case["ledger"])
    assert crossing == next((case["occurrence"][i] for i in range(size)
                             if sum(case["ledger"][:i+1]) > cap), None)
    return dict(truth, first=first, counts=counts, stop=stop, cap=cap,
                profile=case["profile"], hours=case["hours"], family=case["family"],
                feed=case["feed"], delivery=case["delivery"],
                absolute=str(sum(abs(e) for e, _ in errors)), signed=str(sum(e for e, _ in errors)),
                steps=sum(m is not None for _, m in errors),
                movement=str(sum(m for _, m in errors if m is not None)))


def ratio(a, b):
    return round(float(a / b), 6) if b else None


def confusion(p, n, tp, fp):
    return dict(positive=p, negative=n, tp=tp, fp=fp, recall=ratio(tp, p),
                precision=ratio(tp, tp+fp), fpr=ratio(fp, n))


def aggregate(items):
    counts = Counter()
    for item in items:
        counts.update(item["counts"])
    pos = [x for x in items if x["crossing"]]
    days = sum(x["counts"]["days"] for x in pos)
    forecasts = counts["days"] - counts["abstentions"]
    steps = sum(x["steps"] for x in items)
    report = dict(counts=counts, cycles=len(items), breached=len(pos), forecasts=forecasts,
                  blocked_cents=sum(x["blocked"] for x in items),
                  mae_cents=ratio(sum(Fraction(x["absolute"]) for x in items), forecasts),
                  bias_cents=ratio(sum(Fraction(x["signed"]) for x in items), forecasts),
                  adjacent_change_cents=ratio(sum(Fraction(x["movement"]) for x in items), steps),
                  repeat_notices=sum(max(0, x["counts"]["notice_days"]-1) for x in items))
    for key in ("visible", "action", "notice"):
        field = key + "_days"
        tp = sum(x["counts"][field] for x in pos)
        report[key] = confusion(days, counts["days"]-days, tp, counts[field]-tp)
    return report


def quantiles(values):
    if not values:
        return None
    return [sorted(values)[(len(values)-1)//10], median(values)]


def compare(items, key, hours):
    counts = Counter()
    lead, slack, gain = [], [], []
    for x in items:
        stop = x["stop"]
        delay = x["delivery"] + 60 * (x["hours"] if hours is None else hours)
        t = x["first"].get(key)
        a = x["first"].get("action")
        detected = t is not None and t < stop
        candidate = a is not None and a < stop
        if not x["crossing"]:
            counts["false"] += detected
            counts["extra_false"] += candidate and not detected
            counts["avoided_false"] += detected and not candidate
            continue
        value = x["total"] - x["cap"]
        if detected:
            lead.append(stop-t)
            slack.append(stop-t-delay)
        if detected and candidate:
            gain.append(t-a)
        useful = detected and t + delay < stop
        current = candidate and a + delay < stop
        bucket = "useful" if useful else "late" if detected else "missed"
        counts[bucket] += 1
        counts[bucket+"_cents"] += value
        counts["only_candidate"] += current and not useful
        counts["only_reference"] += useful and not current
        counts["neither"] += not useful and not current
        counts["additional_detected"] += candidate and not detected
        counts["lost_detection"] += detected and not candidate
        earlier = candidate and (not detected or a < t)
        counts["candidate_earlier"] += earlier
        counts["reference_earlier"] += detected and (not candidate or t < a)
        counts["earlier_cents"] += value if earlier else 0
        counts["additional_useful_cents"] += value if current and not useful else 0
        counts["lost_useful_cents"] += value if useful and not current else 0
    breaches = counts["useful"] + counts["late"] + counts["missed"]
    return dict(counts, recall=ratio(len(lead), breaches), useful_rate=ratio(counts["useful"], breaches),
                raw_min=quantiles(lead), net_min=quantiles(slack), paired_gain_min=quantiles(gain))


KEYS = ["baseline", "visible", "action", "notice", "equal_pace100"] + [
    prefix + str(level) for prefix in ("equal_", "early_") for level in (*LEVELS, "configured")]


def summarize(before, after):
    groups = defaultdict(list)
    lost, gained = [], []
    for b, x in zip(before, after, strict=True):
        assert b["id"] == x["id"]
        if "action" in b["first"]:
            x["first"]["baseline"] = b["first"]["action"]
        if x["crossing"]:
            old, new = [x["first"].get(k, x["stop"]) < x["stop"] for k in ("baseline", "action")]
            if old != new:
                (gained if new else lost).append(x["id"])
        groups["all"].append(x)
        for key in ("profile", "family", "feed", "hours"):
            groups[f'{key}/{x[key]}'].append(x)
        if x["total"] * 10 >= x["cap"] * 11:
            groups["material"].append(x)
            if x["counts"]["pressure"] >= 3:
                groups["observable"].append(x)
    report = dict(baseline=aggregate(before), lost=lost, gained=gained, groups={})
    for name, items in groups.items():
        keys = KEYS if name == "all" else ("baseline", "action", "equal_configured", "early_configured")
        report["groups"][name] = dict(aggregate(items), response={k: compare(items, k, None) for k in keys})
    report["windows"] = {str(h): {k: compare(after, k, h) for k in KEYS} for h in WINDOWS}
    return report


if __name__ == "__main__":
    split, method = sys.argv[1:]
    if method == "compare":
        report = summarize(*(json.loads(Path(f"{split}-{m}.raw").read_bytes())
                             for m in ("baseline", "candidate")))
    else:
        sys.path.insert(0, str(Path(method).resolve()))
        os.environ["DJANGO_SETTINGS_MODULE"] = "enterprise.settings"
        import django

        django.setup()
        cases, labels = (map(json.loads, Path(split + suffix).read_bytes().splitlines())
                         for suffix in (".jsonl", ".truth.jsonl"))
        report = []
        for case, truth in zip(cases, labels, strict=True):
            assert case["id"] == truth["id"]
            report.append(replay(case, truth, method == "candidate"))
    print(json.dumps(report, sort_keys=True, indent=2 if method == "compare" else None))
