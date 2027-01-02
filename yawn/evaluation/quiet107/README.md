# Can we safely send fewer warnings?

**No tested suppression rule passed.** The release clarifies when the outlook crosses the limit and shows when to check again. It changes no warning times, defaults, thresholds or financial results. All results below are synthetic. A cycle can warrant investigation and still finish within budget.

## Matched control and release

| Panel | Detected / over | ≥1 / ≥3 / ≥7 UTC dates | Material hit | Flagged / within | False notices | Repeat projections | All notices |
|---|---:|---:|---:|---:|---:|---:|---:|
| Historical | 421/462 | 410 / 393 / 313 | 184/198 | 177/402 | 321 | 777 | 8,577 |
| Variable publication | 184/192 | 178 / 166 / 124 | 94/100 | 100/168 | 209 | 395 | 3,102 |
| Independent | 999/1,096 | 982 / 919 / 734 | 819/894 | 343/1,304 | 473 | 1,679 | 21,122 |

First notices lost, gained, delayed or earlier were all zero. Median matched leads in the first two panels were 258 and 219 hours. On the independent panel 957, 857 and 692 warnings preceded the breach date by a full 24, 72 and 168 hours. Seventeen first notices came on the breach date or later. The release retained all 15,265 protected notices and 457 corrections across 75,189 checks. One notice there and six across the historical panels now identify the primary outlook crossing instead of implying greater risk. Count each as a full interruption.

The [locked evaluation](blind/README.md) includes 200 matched pairs with opposite outcomes. At 3,268 shared checks the observable inputs and decisions were identical. In 170 pairs the first warning preceded divergence. With those inputs and a deterministic rule, suppressing these 170 within-budget first warnings would also affect the other member of each pair. This bound applies to these constructed cases only. The 2,400 cases include dependent pairs and deliberately difficult patterns. Do not infer a customer base rate or a deployment effect.

## What failed

First-notice vetoes apply only to the trend and 15% consensus signals. The figures count within-budget first notices withheld and overrun first notices delayed or lost, respectively. Any true delay disqualifies the rule immediately. No claim about eventual false cycles removed follows from these vetoes.

| Require confirmation by | Historical | Variable |
|---|---:|---:|
| Next observation | 99 / 247 | 45 / 86 |
| Straight-line pace | 36 / 78 | 24 / 36 |
| Repeat the last week by weekday | 26 / 60 | 12 / 22 |
| Seven-day median | 55 / 89 | 32 / 42 |
| Either median or straight line | 30 / 62 | 19 / 26 |
| Other six days after a spike | 8 / 6 | 11 / 8 |

The separate repeat experiment (509a60e) removed one false notice on the historical panel, none on variable publication and one on the independent panel. It saved no first interruptions. Independent review identified a stronger failure outside the holdout, which did not simulate acknowledgements. For a 16-day USD 251 budget with threshold 95%, import 50, 60, 10, 10, 10, 10, 10 then append 12, 34 and 31 on successive mornings. Acknowledge after nine days. Control notifies at 7, 8 and 10. Suppression shifts the escalation reference, producing notices at 7 and 9 and leaving the last material escalation acknowledged. The experiment is removed. The case is a permanent test in enterprise/test_watch_priority.py.

## What ships

In Budget, expand **Why watch?** or **Why review now?**. The owner sees whether this revision generated a local notice. Reviewers can inspect the evidence and cycle milestones without the private outbox. A single day above twice the recent median can prompt a conditional check. Keep all recorded charges, then project only future days at the other six days’ mean. A tied peak, delayed report, scheduled assumptions or inadequate data disables the illustration. It cannot clear or postpone a warning. Past forecasts and decisions remain intact.

Next, test new contemporaneous evidence such as an owner-confirmed completed batch with a reliable end date. Require independent verification against repeated workloads, reversals, delayed exports and acknowledgement sequences before changing a warning.

## Reproduce from the repository root

Use the full Git history and Python 3.13. The experiment was frozen before the independent panel was opened. The release comparison reuses that panel for regression only.

```sh
out=$(mktemp -d)
mkdir "$out/base" "$out/release" "$out/control"
git archive 7eafc36 | tar -xf - -C "$out/control"
(cd "$out/control" && python3 -m evaluation.quiet107.replay "$out/base")
python3 -m evaluation.quiet107.replay "$out/release"
python3 -m evaluation.quiet107.diagnose "$out/base" "$out/release"
python3 -m evaluation.reliability88.verify
python3 evaluation/quiet107/blind/replay.py . 509a60e "$out/rejected"
python3 evaluation/quiet107/blind/replay.py . HEAD "$out/paired" '{}'
python3 -m evaluation.quiet107.check "$out/paired"
```

The diagnostics emit the case IDs and timestamps of every affected first warning, reasons for first and repeat false notices and financial exposure in cents and millionths of a credit separately. The paired result digest covers the financial result. No external delivery, receipt, savings or intervention is assumed.
