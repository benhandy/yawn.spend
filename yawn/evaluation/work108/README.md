# Will this job run again?

A batch can dominate a week of spending. Its total is real. Its recurrence is a separate assumption. On the frozen synthetic panel, a conditional forecast reduced false above-budget estimates from 772 to 366 on checks where the scenario was available. It also missed some genuine risks. **No automatic warning suppression shipped.**

## Try it

Run `python3 demo.py` on a clean demo. Choose Aster Studio → Review a one-time job → Try the batch example. An existing budget opens as it is. The exercise creates fictional data only after the explicit start in the dedicated demo, never during a study, restore, login or ordinary workspace visit.

Aster has recorded $200,000 against $310,000. The last seven days include a $70,000 day. Extending that week over the ten days left gives $385,714.29. The owner attributes $60,000 to a model evaluation. Keep every charge in the $200,000. Removing only the attributed amount from the **future rate** gives $10,000 a day and a conditional close of $300,000. Under Workload, choose Change this assumption and add one more run. The same charge once more gives $360,000. The primary outlook, response deadline and warning remain.

In a normal active Budget, look for **Compare a one-time job or rerun**. Skip it if unsure. Confirm one positive share of one of the last seven recorded days, or select one accepted, cent-exact native line. The owner must independently establish the link. No provider execution status, inference from a matching amount, new file format, live credential or extra upload is required. Only one assumption is active. Replacing or withdrawing it preserves history.

## Evidence contract

- The workspace and budget cycle come from the locked active record. One billing scope and unit per cycle. The owner supplies a fictional reference, a supported portion, a status and optionally one expected date this cycle for one rerun at the same amount. This does not model an indefinite series. Use scheduled minimums for dated whole-account floors.
- Daily totals cannot identify jobs. The existing single-scope AWS CUR and FOCUS import paths retain accepted row coordinates. The owner can select one such line within the active digest. Its amount and UTC day come from the stored line. A row identifies a charge only. Unsupported columns, sub-cent allocations, blended attribution and ambiguous rows do not become evidence. No new provider support or download compatibility is claimed.
- At least three complete days through yesterday are required. Keep recorded usage, subtract the share once from the last up-to-seven-day sum and divide by that window. Add a documented rerun once on its expected date. Each future day uses the greater of this amount including regular usage and the account minimum. Use fractions throughout. USD and credits remain separate.
- Stop on the first later day at least as large as the adjusted window median plus the attributed amount. This heuristic prompts investigation. It cannot determine whether the job restarted or whether charges arrived late. Smaller increases can escape it. The comparison ends when the day leaves the window or the expected rerun is recorded. Corrections and accepted source changes require reconfirmation. Scheduled feeds bind to feed identity. Native revisions bind to the complete digest, so even an appended native file requires reconfirmation. Manual snapshots have no independently verified exporter identity.
- Current comparisons are withheld on overdue, failed, paused, conflicted or incomplete evidence. Earlier estimates stay available as historical evidence. A comparison is conditional even with owner confirmation. Finished does not establish no future charges. A rerun is not a scheduled minimum and does not itself trigger an alert.

## Architecture and rollback

Workload capture is an owner-only, CSRF-protected, signed-revision action. One immutable BudgetEvent stores the premise, reviewed revision, UTC confirmation day, recorded value, accepted source binding and exact scenario. Audit events identify actor and workspace. The current reading and next evaluation do not advance on annotations. Background changes re-evaluate the premise alongside the unmodified warning engine. Reviewers see shared evidence without mutation or private outbox access. Export permissions still apply. A first-saved comparison can be scored against the first and revised recorded closes even after withdrawal. A recorded close is not an authenticated invoice.

No schema migration, new dependency, external service or new permissions. Existing archive, retention, workspace isolation and deletion paths apply. An archive ends active use and keeps history. Workspace billing deletion removes the underlying events. Rolling back to f657b72 leaves the additive JSON keys unread. Older writers can drop active context on their next revision, so recheck and reconfirm before relying on a comparison after restoring the newer version. Never restore removed billing data to recover assumptions.

## Independent synthetic results

A locked generator produced 3,200 independent histories plus 400 matched quartets. It exposes reported prefixes at sampled UTC dates, never eventual totals to the engine. It includes incorrect shares, cancellations, missing records, late reports and unplanned restarts. The matched histories are correlated. Status and record labels simulate evidence, not verified provider activity. Read the [protocol](PROTOCOL.md) and [independent methodology](blind/README.md).

| 19,293 eligible checks | Mean absolute error / budget | Median absolute error / budget | Above limit on within-budget cycles | Above limit on overrun cycles |
|---|---:|---:|---:|---:|
| Existing primary | 35.05% | 20.24% | 1,484 | 10,217 |
| Straight line | 32.34% | 17.72% | 1,738 | 10,654 |
| Scenario when available, primary otherwise | 28.74% | 14.41% | 1,078 | 10,105 |

The last row measures hypothetical reliance, not the released warning policy. The reduction in mean error was 6.32 percentage points. An exploratory stratified cluster bootstrap with 1,000 draws gives a 95% interval of 5.89–6.77 points on this generator. Checkpoints weight the averages. Among 6,570 available comparisons the scenario reduced false projections 52.6% but true projected hits dropped from 4,342 to 4,230. Across all eligible checkpoints false projections fell 27.4%. In the independent-only split, mean error fell from 33.08% to 26.39%. Unexpected restarts made error worse, from 56.06% to 65.85% across that subset. The experiment scores the pure estimator, not the probability of correct attribution or successful setup in a workplace.

| Assumed adoption | 0% | 10% | 25% | 50% | 75% | 100% |
|---|---:|---:|---:|---:|---:|---:|
| False above-budget estimates | 1,484 | 1,435 | 1,346 | 1,264 | 1,185 | 1,078 |
| Mean absolute error / budget | 35.05% | 34.34% | 33.42% | 31.96% | 30.36% | 28.74% |

Across 25,146 checks, no control result or transition differed. All 368 corrections remained. Both arms had 6,178 eligible projected or threshold notices, 567 flagged within-budget cycles out of 1,194, 2,293 repeats, 3,318 detected overruns out of 3,606 and 2,789 of 3,047 material overruns detected. Lead was at least 1/3/7 dates for 3,229/2,867/2,123 cycles. Median matched lead was nine dates. Timing is sampled by date, not intraday. Do not equate dates to full elapsed 24-hour periods. Three-date coverage was 79.5%, below 80%. A broader count of projected notices regardless of decision eligibility found 611 within-budget notices. Keep these measures separate.

Vetoing even one nonmandatory first warning when a finished scenario fit the budget would have affected 94 within-budget and 77 overrun first warnings. Keeping later notices fixed would have removed only 78 false cycles while losing 42 genuine warnings and delaying 35 by a median ten dates. This fails the release gate even before testing future escalation effects. No alert has been muted.

## Reproduce

Use Python 3.13 and full Git history from `yawn/`. Outputs are disposable and synthetic.

```sh
out=$(mktemp -d)
(cd evaluation/work108/blind && shasum -a 256 -c lock.sha256)
python3 evaluation/work108/blind/replay.py .. 3261861 "$out"
oracle="$PWD/evaluation/work108/oracle.py"
(cd "$out" && python3 "$oracle")
python3 -m evaluation.work108.report "$out"
python3 -m unittest enterprise.test_workload enterprise.test_watch_priority
```

3261861 was frozen before opening the holdout. Later changes bind sources and add UI, persistence and outcome checks. To repeat the comparison, use a revision from before the move into `yawn/`. The frozen runner expects the original source tree. For application verification use the existing isolated enterprise test and team demo checks. The case-level audit and veto files include each affected group and timestamp. Do not represent this study as customer evidence or savings.
