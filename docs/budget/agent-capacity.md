# Planning agent workloads

Run the commands in this guide from `yawn/`.

In the signed-in local workspace, open **Agent capacity** and choose **Try Aster Studio**. Move daily tasks to **+50%**. Read the new daily volume beside the first day over the allowance. Open **Evidence and assumptions** to see how the new pace changes the balance and estimated charge. The example is opt-in and stays separate from every uploaded bill.

Try **+25%** to see the highest slider setting that still fits. At 750 tasks a day the model leaves 12,000 credits unused. One step higher, 780 tasks a day, first exceeds the allowance on 30 April. The slider moves in five percentage points at a time, so its highest fitting setting can be below the exact daily limit of 766 whole tasks. If the allowance was exceeded before planning began, no setting fits. Check whether the provider permits excess use before scheduling work.

The additional sensitivity keeps the selected volume and tests **25% more credits per future task**. This is an assumption to explore, not an observed retry rate. Aster at +50% volume would use 10,800 × 75 credits after the log, plus 648,000 already consumed. That is 258,000 credits above the allowance, or USD 6,450 if allowed at the supplied flat rate. With 552,000 credits left, 7,360 whole tasks fit this assumption. The shared scenario retains its original 60 credits per task. A calendar note on entered plans identifies past cycles, incomplete UTC days and gaps after the log. Refresh the evidence before scheduling.

Select the scenario to share and choose **Save capacity plan**. Return through **Agent capacity** to see the saved change and date. Both owners and reviewers can experiment and **Reload saved plan**. Only an owner can replace the one shared plan. Use **Spending** to return to the financial review. No estimated overage is posted to the bill.

## What the estimate requires

Use fictional records only. Enter the provider and task, contract and log references, inclusive cycle dates (up to 366 days), last complete UTC day, included usage credits, consumed usage credits and completed tasks. Supply a flat USD price per excess credit only if the contract supports it. An unknown rate leaves cost unavailable. An explicit zero means zero charge. Counts must be positive whole numbers. Credit quantities support six decimal places and the rate supports nine.

Use a single dedicated pool, homogeneous tasks and matched totals across **every** completed day. Include retries in credits and count completed work once. Correct gaps or unrelated usage at source. The form requires the owner to attest coverage. It cannot verify the underlying contract or records. Manual entry stores references and totals only. The fictional example also supplies a daily log.

## Reproduce the Aster Studio estimate

South’s fictional S-04 allowance runs 1–30 April 2026, separately from closed February and March bills. The T-04 log in [agent_math.py](../../yawn/enterprise/agent_math.py) covers 1–18 April.

- 648,000 credits used out of 1,200,000 gives 54% utilization and 552,000 credits remaining.
- 10,800 completed tasks imply 60 credits per comparable task. The remaining allowance supports an estimated 9,200 more, or 766 whole tasks per day spread evenly across 12 days.
- At 600 tasks per day the next 7,200 tasks bring usage to 1,080,000 credits. Another 120,000 credits would remain.
- At 900 tasks per day the next 10,800 tasks bring usage to 1,296,000 credits. Ten projected days use 540,000 credits, leaving 12,000. On 29 April the projected total first exceeds the allowance. The extra credits are 900 × 12 × 60 − 552,000 = 96,000. At USD 0.025 per excess credit, that costs an estimated USD 2,400.

The estimate multiplies completed tasks per elapsed day by the selected volume factor and observed mean credits per task. [forecast.pace_scenario](../../yawn/forecast.py) projects that constant pace from the first unobserved day. Equality uses the last credit. Overage starts strictly above the allowance. When already over, total cycle cost includes excess credits used so far and the first historical breach day is unknown. Comparisons use exact fractions and floor the available whole tasks. Display rounding uses ties to even, with exact forecast credits and charge under the assumptions. The slider selects among 41 server-calculated results from −100% through +100%.

Changes in model, workload mix, batching or retries can change the conversion. Measure a new comparable sample when they change. There is no conversion from invoice dollars, monetary balances, tokens, requests, time limits or concurrent agents. No live availability, enforcement, savings, tiered pricing, taxes or fixed fees are inferred.

## Scope and verification

The original forecast CLI and local dashboard retain daily, recent-window and team analysis. The connected agent tools expose read-only review data. The existing enterprise capacity rehearsal measures upload load. The signed-in planner adds the missing completed-task evidence and scenario comparison. It accepts entered totals and the fixed example, with no live integration or daily file importer.

Run `bash enterprise/local.sh setup` for migration 0008 and runtime grants before starting the workspace. `python -m enterprise test enterprise.test_agent` uses a disposable PostgreSQL database. Independent controls accumulate every slider position day by day and exercise fractional rates, equality, insufficient evidence, authorization, stale forms, deletion and recovery inventory. `bash enterprise/rehearse.sh` restores the surviving business’s plan and checks deletion replay in quarantine.

The plan has forced row policies scoped by workspace and current membership. Save requires a signed, session-bound preview and current owner seat, locks the workspace and advances its generation. This invalidates earlier previews. Saved inputs and scenario persist until replacement or workspace billing deletion, including in the recovery inventory. Audit events retain action names without inputs. A rollback to 0007 drops all plans. Use only a disposable copy, stop writers first and retain the matching migration level for restore checks.
