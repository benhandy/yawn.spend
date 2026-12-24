"""Post-hoc only. Read sealed JSONL from cwd. Print a standalone Markdown report."""

import hashlib
import json
from collections import Counter
from datetime import date, timedelta
from fractions import Fraction
from itertools import accumulate
from pathlib import Path
from statistics import median

from enterprise.watch_math import evaluate
from score_cycles import DIGEST, usd


def records(split):
    raw = Path(split + ".jsonl").read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST[split]:
        raise ValueError("Panel hash mismatch")
    return [json.loads(line) for line in raw.splitlines()]


def inspect(record, stats):
    values = record["cents"]
    cap = record["cap"]
    totals = list(accumulate(values))
    dates = [date.fromisoformat(record["start"]) + timedelta(days=i) for i in range(len(values))]
    policy = dict(start=str(dates[0]), end=str(dates[-1]), scope="test", kind="USD",
                  limit=usd(cap), threshold=90, freshness=0, paused=False, rate="")
    over = next((i for i, total in enumerate(totals) if total > cap), None)
    days = []
    rows = []
    for n, used in enumerate(totals, 1):
        rows.append([str(dates[n-1]), usd(values[n-1])])
        result = evaluate(policy.copy(), rows.copy(), dates[n-1] + timedelta(days=1))
        expected = str(dates[over]) if used > cap else ""
        # A projected date later than the prefix is not an observed crossing.
        actual = result["crossing"] if result["crossing"] <= rows[-1][0] else ""
        stats["prefixes"] += 1
        stats["over"] += used > cap
        stats["equal"] += used == cap
        stats["threshold_equal"] += 10 * used == 9 * cap
        stats["errors"] += (
            actual != expected or result["exhausted"] != (used >= cap)
            or result["reached"] != (10 * used >= 9 * cap)
            or (result["status"] == "over") != (used > cap and n < len(values))
            or (result["status"] == "closed") != (n == len(values))
        )
        if n < 3 or n == len(values) or used > cap:
            continue
        scenarios = [Fraction(item["exact"]) * 100 for item in result["scenarios"]]
        outlook = Fraction(result["outlook_exact"]) * 100
        recent = Fraction(result["projected_exact"]) * 100
        since = Fraction(used * len(values), n)
        union = result["projected_risk"] or result["outlook_risk"]
        stats["flag_errors"] += (
            result["projected_risk"] != (recent > cap)
            or result["outlook_risk"] != (outlook > cap)
            or union != (result["status"] == "projected")
        )
        flags = {"Recent": result["projected_risk"], "Outlook": result["outlook_risk"],
                 "Either forecast": union, "90% reached": result["reached"],
                 "Either or 90%": union or result["reached"]}
        errors = {"Recent": recent - totals[-1], "Outlook": outlook - totals[-1],
                  "Since start": since - totals[-1]}
        covered = min(scenarios) <= totals[-1] <= max(scenarios)
        days.append((over is not None, None if over is None else over - n, flags, errors, covered))
    return days


def pct(num, den):
    return f"{num / den:.2%}" if den else "—"


def summarize(name, cycles, stats):
    days = [day for cycle in cycles for day in cycle]
    print(f"\n## {name}\n")
    print(f"{len(days):,} eligible days. {len(cycles)} cycles. "
          f"{sum(d[-1] for d in days):,} closes inside the scenario envelope "
          f"({pct(sum(d[-1] for d in days), len(days))} of daily projections).\n")
    print("| Signal | Day TP / FP / FN / TN | Day precision | Day recall | Cycle TP / FP / FN / TN "
          "| Cycle precision | Cycle recall | Lead days |")
    print("|---|---|---:|---:|---|---:|---:|---:|")
    for signal in days[0][2]:
        leads = []
        cycle_flags = []
        for cycle in cycles:
            fired = [d[1] for d in cycle if d[2][signal]]
            cycle_flags.append((cycle[0][0], bool(fired)))
            if cycle[0][0] and fired:
                leads.append(max(fired))
        parts = [signal]
        for pairs in ([(d[0], d[2][signal]) for d in days], cycle_flags):
            counts = Counter(pairs)
            tp, fp, fn, tn = [counts[pair] for pair in [(1, 1), (0, 1), (1, 0), (0, 0)]]
            parts.extend([f"{tp} / {fp} / {fn} / {tn}", pct(tp, tp + fp), pct(tp, tp + fn)])
        parts.append(str(median(leads)) if leads else "—")
        print("| " + " | ".join(parts) + " |")
    print("\n| Projection | MAE in USD | Bias in USD |\n|---|---:|---:|")
    for method in days[0][3]:
        errors = [d[3][method] for d in days]
        mae = sum(map(abs, errors)) / (100 * len(days))
        bias = sum(errors) / (100 * len(days))
        print(f"| {method} | {float(mae):,.2f} | {float(bias):+,.2f} |")
    print(f"\n{stats['errors']} discrepancies across {stats['prefixes']:,} actual snapshots, "
          f"including {stats['over']:,} over limit, {stats['equal']} exactly at limit and "
          f"{stats['threshold_equal']} exactly at 90%. "
          f"{stats['flag_errors']} forecast flag discrepancies on eligible days.")


def main():
    print(__doc_report__)
    pooled = []
    counts = Counter()
    for split in DIGEST:
        stats = Counter()
        cycles = [inspect(row, stats) for row in records(split)]
        summarize(split.title(), cycles, stats)
        pooled.extend(cycles)
        counts.update(stats)
    summarize("Pooled", pooled, counts)
    # Explicit boundary checks separate from the forecast accuracy population.
    examples = Counter()
    for cents in ([300, 300, 300, 100, 0, 1, 0], [900, 100, 0, 0], [1000, 1, 0, 0]):
        inspect(dict(start="2023-01-01", cents=cents, cap=1000), examples)
    print(f"\n## Separate boundary controls\n\n{examples['errors']} actual discrepancies in "
          f"{examples['prefixes']} snapshots, including {examples['equal']} at exactly USD 10 "
          f"and {examples['threshold_equal']} at exactly USD 9. "
          "The cases cover equality followed by no charge, a one-cent overrun, "
          "an early crossing and a cycle closing exactly at the cap.")
    if counts["errors"] or counts["flag_errors"] or examples["errors"] or examples["flag_errors"]:
        raise SystemExit("Discrepancy detected")


__doc_report__ = """# Post-hoc operational analysis

This secondary analysis reuses both previously scored synthetic panels at
commit `30874ff`. No tuning or new blind test was performed. Run
`PYTHONPATH="$ROOT" python3 "$PANEL/operations.py" > OPERATIONS.md` from the
scratch directory described in [the protocol](PROTOCOL.md), using the frozen
checkout as ROOT.

A day is eligible after three closed days, with time remaining and no prior
strict overrun. The positive outcome is a final total above the limit. Either
forecast means the recent or outlook risk flag is true. The 90% signal is an
observed usage fact. Its precision and recall below describe its usefulness
as a warning of later overrun. The last row counts any of these signals.
These are evaluation states, independent of notification delivery or deduplication.
A cycle alerts if any eligible day alerts. Lead is the median number of days
from first signal to actual overrun among detected cycles. Zero means today.

The envelope spans the lowest through highest exact scenario close, inclusive.
It has no assigned probability. Dollar bias is forecast minus final total,
averaged across days. A union of flags has no single dollar estimate.

Actual checks use every closed prefix, including the first two days and cycle
close. Integer-cent running totals independently establish the first date above
limit, exhaustion at or above limit, the 90% flag and over or closed status.
Projected future dates do not count as actual crossings. Forecast checks compare
both flags with strict exact-total comparisons and the union with projected status.
"""


if __name__ == "__main__":
    main()
