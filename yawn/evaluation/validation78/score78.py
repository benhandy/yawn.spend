"""Sealed replay. Each run uses just one application tree in its own process."""

import argparse
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, time, timedelta
from fractions import Fraction
from itertools import accumulate
from pathlib import Path
from statistics import median

from generate78 import snapshots


def usd(value):
    return f"{value // 100}.{value % 100:02}"


def ratio(a, b):
    return round(float(a / b), 8) if b else None


def confusion(pairs):
    counts = Counter(pairs)
    tp, fp, fn, tn = [counts[key] for key in [(1, 1), (0, 1), (1, 0), (0, 0)]]
    return dict(tp=tp, fp=fp, fn=fn, tn=tn, precision=ratio(tp, tp + fp),
                recall=ratio(tp, tp + fn), fpr=ratio(fp, fp + tn))


def replay(case, truth, candidate):
    from enterprise.watch import _transition
    from enterprise.watch_math import evaluate

    if candidate:
        from enterprise.freshness import describe

    start = date.fromisoformat(case["start"])
    length = len(case["cents"])
    dates = [str(start + timedelta(days=i)) for i in range(length)]
    cap = case["cap"]
    policy = dict(start=dates[0], end=dates[-1], scope="test", kind="USD",
                  limit=usd(cap), threshold=case["threshold"], freshness=0, paused=False, rate="")
    old = dict(result={}, rows=[], policy={}, active=False, acknowledged=False, peak=0)
    metrics = Counter()
    decisions = []
    for day, shown in snapshots(case):
        today = start + timedelta(days=day)
        n = len(shown)
        used = sum(shown)
        lag = min(day, length) - n
        rows = [[dates[i], usd(v)] for i, v in enumerate(shown)]
        corrected = rows[:len(old["rows"])] != old["rows"]
        metrics["corrections"] += corrected
        metrics["snapshots"] += 1
        metrics["missing_days"] += lag > 0
        if candidate:
            info = describe(dict(policy=policy, rows=rows), {}, datetime.combine(today, time(), UTC))
            status = "waiting" if not n else "closed" if n == length else "stale" if lag else "current"
            metrics["freshness_errors"] += (
                info["lag"] != lag or info["status"] != status
                or info["cutoff"] != (dates[n-1] if n else "")
                or info["current"] != (status == "current")
            )
        if not n:
            metrics["empty"] += 1
            if day < length and (not truth["breach"] or day < truth["breach"]):
                decisions.append(dict(day=day, lag=lag, forecast=None, reached=False,
                                      raw=False, action=False, notice=False, new_notice=False,
                                      projection=False))
            continue
        result = evaluate(policy.copy(), rows, today)
        if old["rows"] == rows and old["result"] == result:
            state = dict(old, notice="")
        else:
            state = _transition(old, policy, result, corrected)
        old = dict(state, policy=policy, rows=rows, result=result)
        notice = bool(state["notice"])
        status = result["status"]
        actionable = bool(state["actionable"] if candidate else state["active"])
        risk = status in ("projected", "threshold", "over")
        metrics["notices"] += notice
        metrics["action_notices"] += notice and actionable and risk
        metrics["hold_notices"] += notice and status in ("missing", "stale")
        metrics["threshold_hits"] += used * 100 >= cap * case["threshold"]
        metrics["threshold_errors"] += result["reached"] != (used * 100 >= cap * case["threshold"])
        metrics["exhaustion_errors"] += result["exhausted"] != (used >= cap)
        metrics["breached_snapshots"] += used > cap
        if used > cap:
            crossed = next(i for i, total in enumerate(accumulate(shown)) if total > cap)
            metrics["crossing_errors"] += result["crossing"] != dates[crossed]
        if not lag and n < length and used > cap:
            metrics["fresh_open_breaches"] += 1
            metrics["unflagged_breaches"] += status != "over" or not actionable
        if lag:
            metrics["delayed_with_rows"] += 1
            metrics["delayed_projections"] += status == "projected"
        if n == length:
            metrics["closed"] += 1
            metrics["close_errors"] += (status != "closed" or used != truth["total"])
        # Day is count of elapsed days. A warning before today's spend can have zero lead.
        if day >= length or (truth["breach"] and day >= truth["breach"]):
            continue
        forecast = None
        if n >= 3 and not lag and used <= cap:
            forecast = Fraction(result["outlook_exact"] or result["projected_exact"]) * 100
        decisions.append(dict(
            day=day, lag=lag, forecast=forecast, reached=result["reached"],
            raw=status in ("projected", "threshold"), action=actionable and risk,
            notice=notice and actionable and risk, new_notice=notice,
            projection=actionable and status == "projected" and not result["reached"],
        ))
    return dict(truth, cap=cap, length=length, feed=case["feed"], family=case["family"],
                threshold=case["threshold"], metrics=metrics, days=decisions)


def classify(cycles, key):
    days, events, leads, missed = [], [], [], []
    flips = pairs = repeats = 0
    first = {}
    for cycle in cycles:
        actual = bool(cycle["breach"])
        flags = [d[key] for d in cycle["days"]]
        days.extend((actual, flag) for flag in flags)
        events.append((actual, any(flags)))
        pairs += max(0, len(flags) - 1)
        flips += sum(a != b for a, b in zip(flags, flags[1:]))
        repeats += max(0, sum(flags) - 1)
        if actual and any(flags):
            lead = cycle["breach"] - 1 - cycle["days"][flags.index(True)]["day"]
            leads.append(lead)
            first[cycle["id"]] = lead
        elif actual:
            missed.append(cycle["total"] - cycle["cap"])
    summary = dict(daily=confusion(days), cycle=confusion(events),
                   missed_exposure_usd=usd(sum(missed)), median_lead=median(leads) if leads else None,
                   zero_lead=leads.count(0), positive_lead=len(leads) - leads.count(0))
    if key in ("notice", "new_notice"):
        summary["repeat_notices"] = repeats
    else:
        summary.update(flips=flips, pairs=pairs, flip_rate=ratio(flips, pairs))
    return summary, first


def accuracy(cycles):
    errors = []
    scaled = []
    movement = []
    for cycle in cycles:
        prev = None
        for day in cycle["days"]:
            value = day["forecast"]
            if value is not None:
                errors.append(value - cycle["total"])
                scaled.append(abs(errors[-1]) / cycle["cap"])
                if prev is not None:
                    movement.append(abs(prev - value) / cycle["cap"])
            prev = value
    return dict(n=len(errors), mae_usd=ratio(sum(map(abs, errors)), len(errors) * 100),
                bias_usd=ratio(sum(errors), len(errors) * 100),
                mae_cap=ratio(sum(scaled), len(errors)), pairs=len(movement),
                movement_cap=ratio(sum(movement), len(movement)))


def score(cycles):
    groups = defaultdict(list)
    for c in cycles:
        groups["all"].append(c)
        for key in ["family", "feed", "threshold"]:
            groups[f"{key}/{c[key]}"].append(c)
        for key in ["material", "observable"]:
            if c[key]:
                groups[key].append(c)
    output = {}
    first = {}
    for name, items in groups.items():
        totals = Counter()
        for c in items:
            totals.update(c["metrics"])
        stats = dict(cycles=len(items), metrics=totals, forecast=accuracy(items),
                     exposure_usd=usd(sum(max(0, c["total"] - c["cap"]) for c in items)))
        for key in ("raw", "action", "notice", "projection", "reached", "new_notice"):
            stats[key], leads = classify(items, key)
            if name == "all":
                first[key] = leads
        output[name] = stats
    return dict(groups=output, lead_by_id=first)


def compare(base, current):
    pairs = {}
    for key in ("action", "notice"):
        before, after = (entry["lead_by_id"][key] for entry in (base, current))
        common = before.keys() & after.keys()
        pairs[key] = dict(lost=sorted(before.keys() - after.keys()),
                          gained=sorted(after.keys() - before.keys()),
                          delayed=sum(after[k] < before[k] for k in common),
                          earlier=sum(after[k] > before[k] for k in common),
                          unchanged=sum(after[k] == before[k] for k in common))
    return pairs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=("validation", "holdout"))
    parser.add_argument("method", choices=("baseline", "candidate", "compare"))
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    for line in Path("SHA256SUMS").read_text().splitlines():
        digest, path = line.split()
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != digest:
            raise ValueError(path)
    if args.method == "compare":
        report = compare(*(json.loads(Path(f"{args.split}-{mode}.json").read_text())
                           for mode in ("baseline", "candidate")))
    else:
        sys.path.insert(0, str(args.root.resolve()))
        os.environ["DJANGO_SETTINGS_MODULE"] = "enterprise.settings"
        import django

        django.setup()
        cases, labels = (map(json.loads, Path(args.split + suffix).read_bytes().splitlines())
                         for suffix in (".jsonl", ".truth.jsonl"))
        results = []
        for case, truth in zip(cases, labels, strict=True):
            if case["id"] != truth["id"]:
                raise ValueError(case["id"])
            results.append(replay(case, truth, args.method == "candidate"))
        report = score(results)
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
