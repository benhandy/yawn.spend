# Frozen warning and freshness evaluation

**Keep early forecasts visible.** The candidate reduced repeat notices and
false positives. On final holdout it also dropped 14 advance warnings, delayed
218 of the 286 retained and brought none forward. An action badge alone would
miss USD 86,527.74 more synthetic overage than baseline. Neither the distribution
nor the dollar amounts estimate customer outcomes.

[Protocol](PROTOCOL.md) and [input hashes](SHA256SUMS) were committed at
60c6326 before the candidate freeze. The same generator, labels, scoring
code and replay rules ran unmodified on both archives, validation before
holdout, with no tuning. Each column covers 768 synthetic cycles.

| Measure | Validation baseline | Validation candidate | Holdout baseline | Holdout candidate |
|---|---:|---:|---:|---:|
| Daily action TP / FP / FN / TN | 3484 / 1495 / 5202 / 9672 | 2339 / 723 / 6347 / 10444 | 3285 / 1675 / 5113 / 9854 | 2208 / 893 / 6190 / 10636 |
| Daily precision | 69.97% | 76.39% | 66.23% | 71.20% |
| Daily recall | 40.11% | 26.93% | 39.12% | 26.29% |
| Daily false positive rate | 13.39% | 6.47% | 14.53% | 7.75% |
| Action state flips | 1,441 | 829 | 1,376 | 858 |
| Cycle action TP / FP / FN / TN | 314 / 229 / 51 / 174 | 299 / 157 / 66 / 246 | 300 / 245 / 54 / 169 | 286 / 171 / 68 / 243 |
| Cycle precision | 57.83% | 65.57% | 55.05% | 62.58% |
| Cycle recall | 86.03% | 81.92% | 84.75% | 80.79% |
| Cycle false positive rate | 56.82% | 38.96% | 59.18% | 41.30% |
| Observable material detected | 125/125 | 123/125 | 105/105 | 105/105 |
| All material detected | 224/265 | 211/265 | 212/257 | 200/257 |
| Median lead, days | 15 | 7 | 15 | 8 |
| First flagged on crossing day | 14 | 19 | 19 | 25 |
| Missed exposure, USD | 349,854.43 | 415,607.18 | 229,125.16 | 315,652.90 |
| Total exposure, USD | 1,348,145.27 | 1,348,145.27 | 1,070,477.19 | 1,070,477.19 |
| Advance actionable notices | 1,725 | 1,008 | 1,621 | 983 |
| Repeated advance actionable notices | 1,182 | 552 | 1,076 | 527 |
| Actionable notices through close | 2,010 | 1,295 | 1,892 | 1,254 |
| All notices through close | 6,006 | 5,130 | 5,898 | 5,124 |
| Hold notices | 2,329 | 2,329 | 2,332 | 2,332 |
| Forecasts | 13,798 | 13,798 | 13,906 | 13,906 |
| MAE, USD | 5,055.58 | 5,055.58 | 3,758.19 | 3,758.19 |
| Signed bias, USD | −1,730.84 | −1,730.84 | −561.48 | −561.48 |
| Mean absolute error / cap | 23.86% | 23.86% | 22.97% | 22.97% |

## Decision against holdout goals

Four goals passed. Both policies flagged all 1,051 fresh open breached
snapshots. Candidate observable material recall exceeded 95%, daily FPR was
below 10%, and repeat actionable notices fell 51.02%. Three goals missed.
Daily precision was below 90%, false action cycles fell 30.20% against a
goal above 40%, and forecast MAE was unchanged against a goal above 10%
improvement. All notices fell only 13.12%. Notice counts are emitted state
transitions with no acknowledgements. No human investigations were measured.

Identical prefixes illustrate the limit. The candidate flagged 16 of 48 shock
cycles and the corresponding 16 quiet cycles. Baseline flagged 19 of each.
In validation, the candidate lost 15 warnings, delayed 216 and gained none.
The observable subset selects sustained visible overages. It covers just
105 of 257 material holdout overruns.

## Audit and limitations

Candidate freshness agreed on 22,351 validation and 22,299 holdout openings,
including 5,269 and 5,281 with absent days. The empty-feed check exercised
the freshness helper only. No delayed snapshot showed projected status.
Both archives matched observed crossing dates on 1,831 and 1,729 breached
snapshots respectively. Neither showed threshold or exhaustion mismatches.
Fresh open breached actions also matched on all 1,217 validation instances.

Three fixtures scheduled corrections on day 15 after all 14 rows had already
arrived. The replay stops at the last arrival. Both archives therefore show
one validation and two holdout close discrepancies against corrected truth.
The unresolved amounts were USD 3.18 (2027-09-11-weekdays-28), USD 7,497.00
(2028-04-16-ramp-44) and USD 32.82 (2028-10-10-ramp-42). All three remain
in scoring. This run does not establish recovery after a late post-close
revision. Feed schedules are synthetic and the USD-only test exercises pure
functions outside the application scheduler, storage and delivery paths.

## Reproduce

From repository root run `sh evaluation/validation78/replay.sh` with full
Git history and the enterprise environment in `.venv` (tested on CPython
3.13.2, Django 5.2.20). An optional new directory argument retains both
archived trees and the generated inputs and outputs. The runner uses an
unused socket placeholder for Django settings. No database is required.

[Result digests](RESULTS.sha256) cover the original indented JSON emitted
by the scorer. The runner also checks semantic equality with these compact
copies. The reports contain breakouts by feed, threshold, family and signal,
and paired cycle IDs for follow-up.

| Split | 7744b3f | bea0e4c | Paired changes |
|---|---|---|---|
| Validation | [Baseline](validation-baseline.json) | [Candidate](validation-candidate.json) | [Lead](validation-compare.json) |
| Holdout | [Baseline](holdout-baseline.json) | [Candidate](holdout-candidate.json) | [Lead](holdout-compare.json) |
