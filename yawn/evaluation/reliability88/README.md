# How much warning survives a late bill?

Synthetic regression study on 160 distinct USD histories. Each row has the same 122 overruns and 38 cycles within budget. Repeated schedules and settings do not create new independent histories. See the [protocol](PROTOCOL.md) and [independent AI generator](panel.py).

## Default response setting

| Delivery | ≥3 days | 1–2 days | Same day | Late | Absent | Flagged within budget | Repeat projections | All notices |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Clean | 99 | 8 | 3 | 0 | 12 | 14 | 156 | 949 |
| Corrected | 90 | 9 | 1 | 9 | 13 | 27 | 193 | 1,327 |
| Always delayed | 0 | 0 | 0 | 0 | 122 | 0 | 0 | 1,952 |
| Always delayed + corrections | 0 | 0 | 0 | 0 | 122 | 0 | 0 | 2,130 |
| Temporary outages | 89 | 12 | 5 | 0 | 16 | 14 | 170 | 1,677 |
| Temporary outages + corrections | 88 | 8 | 3 | 9 | 14 | 27 | 163 | 1,924 |

Clean coverage was 81.1%. With temporary outages and corrections it was 72.1%. Twelve previously early cases lost that lead and one gained it. Nine of the 122 overruns left no opportunity for a three-day warning even on clean data. The denominator retains those cases. A cycle within budget can merit investigation. The data cannot establish wasted effort or prevented spending.

With corrections alone, 31 histories switched overrun status between first complete close and final statement. Another 38 moved the crossing date. The timing category changed in 35, including the status flips. Revisions never rewrite prior notices.

**Evidence availability matters.** Independent review identified that the two always-delayed schedules never caught up before close. Zero projections confirm the stale hold. They also show why an owner needs a current export. The two temporary outage arms were added after seeing this limitation. They test recovery after one, two and four missed checks. These schedules assume immediate confirmation of valid amendments.

## Response window trade-off

| Delivery | ≥3 days, default → 7-day setting | ≥7 days | Flagged within budget | Repeat projections |
|---|---:|---:|---:|---:|
| Clean | 99 → 99 | 59 → 79 | 14 → 16 | 156 → 240 |
| Corrected | 90 → 92 | 66 → 70 | 27 → 27 | 193 → 255 |
| Temporary outages | 89 → 97 | 59 → 79 | 14 → 16 | 170 → 248 |
| Temporary outages + corrections | 88 → 90 | 64 → 68 | 27 → 27 | 163 → 215 |

Keep the default. On the last schedule, the longer setting bought two additional cases with at least three days and 52 more repeat notices. Removing correction-triggered notices from the count while preserving the actual transition history gives stricter coverage of 82 → 88. This sensitivity cannot tell us how a policy suppressing corrections would behave.

Notice totals include setup, missing evidence, stale evidence, risk changes, resolutions and closure. Repeat projections count every additional notice on a projected-risk revision. Some are important escalations. This measures local records, not delivery or actual workload. Amounts, limits and posting delays are deliberately structured and correlated. No customer, provider or human performance is inferred.

## Reproduce

From the repository root with normal Python assertions enabled, run

```sh
python3 -m unittest evaluation.test_reliability88
python3 -m evaluation.reliability88.verify --audit /tmp/warning88.jsonl
# Optional PostgreSQL parity check in the configured enterprise test environment
.venv/bin/python -m enterprise test enterprise.test_warning_reliability
```

Omit `--audit` to check without writing a file. Choose a new file for each export. Each line contains the curve ID, delivery mode, response setting, first and final crossing offsets, projection notice offsets, all notice offsets and statuses, correction offsets, first eligible forecast day and outcome buckets. Day zero is 14 February 2028 UTC. Null means absent. `quiet` means no projection notice on a cycle within budget. Other notice types may exist. `investigate` means one or more projection notices on a cycle within budget.

The [reference](expected.json) pins both source and per-cycle digests alongside aggregate results. Investigate any difference before accepting a new reference. The PostgreSQL sample checks manual replacement plus scheduled budget checks. File transport, retries and time to approve corrections are outside this simulation.
