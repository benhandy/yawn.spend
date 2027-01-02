# Can a warning arrive earlier without creating more alarms?

Yes for some local files. The model, thresholds and default schedule are unchanged. These are synthetic local events. No delivery, savings, calibrated probability or customer outcome was measured.

## Where the 60 misses came from

The April stress panel had 148 known final totals. Ten were already over, leaving 138 eligible snapshots. Of 94 over-budget closes, 34 received a projected-risk notice, 12 at least three calendar dates ahead. Nine of 44 within-budget closes also triggered one. These are individual snapshots, not continuous monitoring.

* Five misses had a crossing projection on Watch. Four left at least three dates. A notice on every risky snapshot would also increase false alarms from nine to 12.
* 31 crossed only under another scenario. A stress path is not an estimate of likelihood.
* 24 had no crossing under any path. Absence of a signal cannot prove an overrun was unpredictable.

All were current. The generator samples future spend independently of the continuation of a trend. The 60 misses represent $796,243,524 across artificial USD cases of deliberately disparate sizes. This is benchmark exposure, not a customer portfolio. Replaying complete prefixes daily would flag 24 of 60 at least three dates ahead. That sensitivity uses the original even allocation of the remaining bill, with any cents left on the final day. The allocation exists only for scoring. Earlier publication, changes in behavior and preventability are unknown.

[Cutoffs](cutoffs.json) retain all known-close inputs in cents, including the ten already over. The source evaluation and holdout files were locked as SHA-256 98ee8b3108596023a02290dd0ca2ce616865e7e6736bb6ac2e82dbd9d7f0c635 and d72cbb0c33c8d038d729bb56eebf7940cdce0e32d80bfe88bec66b710be7e3a3. The historical panels were not edited.

## Full cycles

The [protocol](PROTOCOL.md) counts every projected-status notice, even on a correction. Lead subtracts the first notice date from the first settled service date strictly over budget. Same-day order is unknown. The fresh AI holdout uses integer cents and microcredits, across 12 families and six reporting modes. It sets some limits relative to synthetic final spending to force difficult near-equality cases. These rates are conditional on that mix.

| Held-out cycles | At least 1 / 3 / 7 dates ahead | Within budget flagged | Repeat projections | Total notices |
| --- | --- | --- | --- | --- |
| 864 original, either schedule | 410 / 393 / 313 of 462 | 177 of 402 | 777 | 8,577 |
| 360 timing confirmation, either schedule | 178 / 166 / 124 of 192 | 100 of 168 | 395 | 3,102 |

On the first panel median lead was 11 dates among 421 notified overruns. Eleven same-date, zero later, 41 without a projection notice. Of 421 with a fresh projected risk at least three dates ahead, 393 had an early notice. Excluding correction-triggered notices reduces early coverage to 384/462. Scoring the first close instead of the settled close gives 385/453. Material coverage was 172/198. USD timely exposure was $2,084,969.54 of $2,296,589.27. Credits are separate.

Cycle-to-date spreadsheet pace flagged 348 overruns early and 171 within budget. Seven-day pace flagged 389 early and 191 within budget. Against seven-day pace the monitor gained 28 and lost 24 early cases. That four-case advantage is inconclusive. The selected outlook had 19.817% mean absolute error as a share of budget across 8,295 eligible USD prefixes, versus 21.776% at seven-day pace and 23.288% for cycle pace. Mean signed error was −$3,872.75. These are prefix-weighted results. The same history contributes multiple dependent estimates. Simple flags have no escalation policy.

## Timing and noise

A week of evidence with every scenario projecting 15% over, before day ten, was too aggressive. Across 960 reliability88 streams it advanced 117 true first notices but added six within-budget interruptions and 65 repeats. Rejected. An early scheduling prototype also shifted the next missing-data check and added stale warnings. The corrected worker keeps the regular check anchored.

With publication at 06:00 UTC and a noon daily poll, an extra 06:00 read advanced all 421 first overrun notices and 177 false warnings by six hours. Publication at 06:01 erased the benefit. In the separate variable-release confirmation, 94/184 first notices on overruns gained six hours, 90 were unchanged. Of 100 false warnings 53 also came earlier. No notice date, text, status or correction flag changed. Scheduled reads rose from 13,680 to 24,653. Separate watch checks rose from 1,782 to 6,178. The design assumes at most one cumulative release per day by noon, a running worker and immediate correction approval. Late or superseded files can change which revisions are seen. More frequent reads cannot recover unavailable bills.

## Reproduce

Use Python 3.13 with assertions and the complete Git history. Run the quick checks directly. The two sealed adjudicators compare pinned Git archives. Use a new temporary directory for their output.

```sh
python3 -m evaluation.lead106.verify
python3 -m evaluation.lead106.cutoffs
python3 -m evaluation.lead106.challenge
python3 -m evaluation.lead106.accuracy
work=$(mktemp -d)
cp -R evaluation/lead106/blind evaluation/lead106/confirm "$work/"
OUT="$work/blind"
python3 "$OUT/generator.py"
python3 "$OUT/compare.py" d135c65ad6c1f61989e01359d0900f93f3b1052b
python3 "$OUT/timing.py"
OUT="$work/confirm"
python3 "$OUT/generate.py"
python3 "$OUT/run.py"
python3 "$OUT/score.py"
(cd "$OUT" && shasum -a 256 -c results.sha256)
```

[Original evaluation](blind/README.md) · [Separate timing confirmation](confirm/README.md) · [Historical missed publications and catch-up](../fresh91/PROTOCOL.md)
