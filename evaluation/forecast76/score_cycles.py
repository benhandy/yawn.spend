"""Run from the checkout with PYTHONPATH=. and an explicit split."""

import argparse
import hashlib
import json
from collections import defaultdict
from datetime import date, timedelta
from fractions import Fraction
from itertools import accumulate
from pathlib import Path
from statistics import median

DIGEST = {
    "validation": "5a690010ce821377a1a2649de0abbe4a52568957803f1d871096731f46a96305",
    "holdout": "bdac3a46886120cf9783374c4f5bc2b7047990777ed80ceff539436d3dd583b8",
}


def usd(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def horizon(remaining):
    for upper, label in [(3, "01-03"), (7, "04-07"), (14, "08-14")]:
        if remaining <= upper:
            return label
    return "15+"


def forecasts(record, evaluate):
    start = date.fromisoformat(record["start"])
    values, cap = record["cents"], record["cap"]
    dates = [start + timedelta(days=i) for i in range(len(values))]
    policy = dict(
        start=str(start), end=str(dates[-1]), scope="test", kind="USD",
        limit=usd(cap), threshold=90, freshness=0, paused=False, rate="",
    )
    for n, used in enumerate(accumulate(values), 1):
        if used > cap or n == len(values):
            break
        if n < 3:
            continue
        rows = [[str(dates[i]), usd(values[i])] for i in range(n)]
        result = evaluate(dict(policy), rows, dates[n])
        exact = result.get("outlook_exact") or result["projected_exact"]
        remaining = len(values) - n
        recent = values[max(0, n - 7):n]
        yield n, {
            "candidate": Fraction(exact) * 100,
            "last_seven": used + Fraction(sum(recent) * remaining, len(recent)),
            "since_start": Fraction(used * len(values), n),
        }


def ratio(a, b):
    return round(a / b, 8) if b else None


def summarize(rows):
    # One row per eligible observation. Cycle counts use any warning in the group.
    by_cycle = defaultdict(list)
    tp = fp = fn = tn = flips = pairs = 0
    absolute = normalized = movement = 0.0
    for key, actual, warning, lead, excess, error, scaled, change, flipped in rows:
        by_cycle[key].append((actual, warning, lead, excess))
        tp += actual and warning
        fp += not actual and warning
        fn += actual and not warning
        tn += not actual and not warning
        absolute += error
        normalized += scaled
        if change is not None:
            pairs += 1
            movement += change
            flips += flipped
    leads = []
    missed = false_cycles = positive = lost = exposure = 0
    for observations in by_cycle.values():
        actual, _, _, excess = observations[0]
        warnings = [lead for _, warning, lead, _ in observations if warning]
        exposure += excess
        if actual:
            positive += 1
            if warnings:
                leads.append(max(warnings))
            else:
                missed += 1
                lost += excess
        elif warnings:
            false_cycles += 1
    return dict(
        observations=len(rows), tp=tp, fp=fp, fn=fn, tn=tn,
        recall=ratio(tp, tp + fn), precision=ratio(tp, tp + fp), fpr=ratio(fp, fp + tn),
        mae_usd=ratio(absolute, 100 * len(rows)),
        mae_cap_fraction=ratio(normalized, len(rows)), adjacent_pairs=pairs,
        flips=flips, flip_rate=ratio(flips, pairs),
        mean_change_cap_fraction=ratio(movement, pairs),
        cycles=len(by_cycle), overrun_cycles=positive, missed_cycles=missed,
        false_alert_cycles=false_cycles, cycle_recall=ratio(len(leads), positive),
        cycle_precision=ratio(len(leads), len(leads) + false_cycles),
        cycle_fpr=ratio(false_cycles, len(by_cycle) - positive),
        median_first_lead_days=median(leads) if leads else None,
        exposure_usd=usd(exposure), missed_exposure_usd=usd(lost),
    )


def score(records, evaluate):
    groups = defaultdict(list)
    excluded = 0
    for record in records:
        cap = record["cap"]
        values = record["cents"]
        final = sum(values)
        crossing = next((i for i, total in enumerate(accumulate(values)) if total > cap), None)
        previous = {}
        for n, predictions in forecasts(record, evaluate):
            bucket = horizon(len(values) - n)
            for method, prediction in predictions.items():
                warning = prediction > cap
                change = None
                flipped = False
                if method in previous:
                    old = previous[method]
                    change = float(abs(prediction - old) / cap)
                    flipped = warning != (old > cap)
                previous[method] = prediction
                error = abs(prediction - final)
                item = (
                    record["id"], final > cap, warning,
                    crossing - n if crossing is not None else None,
                    max(0, final - cap), float(error), float(error / cap), change, flipped,
                )
                for group in ("overall", "family/" + record["family"], "days_left/" + bucket):
                    groups[group, method].append(item)
        excluded += not previous
    scores = defaultdict(dict)
    for (group, method), rows in groups.items():
        scores[group][method] = summarize(rows)
    return dict(excluded_cycles=excluded, scores=scores)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=DIGEST)
    args = parser.parse_args()
    raw = Path(args.split + ".jsonl").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == DIGEST[args.split]
    from enterprise.watch_math import evaluate

    report = score(map(json.loads, raw.splitlines()), evaluate)
    print(json.dumps(report, sort_keys=True, indent=2))
