# Scheduled spending · paired synthetic evaluation

Compare the same immutable publication stream and budget with and without a plan known at setup. Use one fresh independent AI panel of 400 distinct 30-day USD histories with temporary reporting gaps. Score all cases, including inaccurate schedules. No calibration or selecting cases by outcome. Retain both prior zero-plan panels.

Use the [previous timing definition](../intermittent89/PROTOCOL.md). A local projected-risk notice qualifies at least three UTC dates before the first strict crossing calculated from the final daily statement. Include every overrun in the denominator. Count each further projected-risk notice, including corrections and mandatory escalations, as a repeat. Target strictly above 80% overall and no increase in total repeats versus the same histories without plans. Report provisional and other histories separately, including within-budget investigations, sensitivity excluding correction-triggered notices, total local notices, gains and losses. The owner approves valid corrections immediately. No inference about actual receipt, human response or savings.

Forecast each planned date at the higher of the ordinary selected estimate and the owner's minimum for the entire account that day. Never add the whole amount to baseline usage. Do not modify observed spending, recent pace, thresholds or the held-data rules. Report failed goals.

Secondary timing diagnostic only. Advance each stream's entire publication calendar by its fixed initial latency (first publication day minus one), preserving intervals, gaps, provisional values and amendments. Verify no statement extends beyond its simulated release day. Score all 400 again with the same rule. This shifts the outage relative to the cycle. It cannot replace the original test or count as a fresh panel.

## Results

The independent synthetic panel was sealed before implementation. The first blind run is in [initial.json](initial.json). After independent review, the final rule escalates an uncovered minimum and keeps a distant conditional schedule-only risk on Watch. The final replay uses the same cases and cannot serve as a second blind test.

| Feed and cohort | Overruns | Early without → with plans | Repeat notices | Within-budget investigations |
|---|---:|---:|---:|---:|
| Original, all | 219 | 44 → 55 | 78 → 160 | 25 → 35 |
| Original, revised | 112 | 20 → 27 | 37 → 80 | 12 → 19 |
| Original, unchanged | 107 | 24 → 28 | 41 → 80 | 13 → 16 |
| Faster, all | 219 | 156 → 209 | 292 → 618 | 89 → 134 |

**Joint target missed.** Original coverage rose from 20.1% to 25.1%. In 293 of 400 streams a persistent delay prevented complete daily coverage before close. Those streams include 160 overruns. The stale hold remained in force. The faster diagnostic reached 95.4% with scheduled spending and 71.2% without. Neither run lost an early case. Excluding corrections as qualifying notices leaves early counts unchanged. Total local notices rose from 4,097 to 4,157 on the original calendar and from 2,784 to 3,039 on the faster one. Repeats include required escalations even when a reviewer would welcome the update.

Run `python3 -m evaluation.commitments90.verify` and repeat with `--faster`. Add `--audit NEW_FILE` for paired outcomes. These checks pin reproducibility, including the failed target. Before expanding use, test feed catch-up and distinct reasons for repeat interruptions on fresh histories. No evidence of real delivery, prevented spend or customer behavior.
