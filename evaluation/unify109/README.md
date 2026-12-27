# A decision in one visit

Start with `python3 demo.py` and fictional data. In a fresh Aster Studio, choose **Review a one-time job** and start the batch example. Return to Spending. Compare the estimate with the owner's assumption, open Recorded, then try a lower daily amount. Sign out. **Compare bills** jumps to the last two bills. Read-only reviewers can inspect the same totals and run an unsaved comparison. The offline public review has its own fixed June example.

## What counts as evidence

* One active budget per workspace. The home view uses the same coverage gate and selected projection as Budget. Previous-week and last-week averages compare consecutive, complete recorded days. Follow-up changes are measured from the saved decision. Logging in does not create a financial baseline.
* Recorded charges, projected crossings and owner scenarios remain separate. A finished batch cannot dismiss a warning. The [event study](../events109/README.md) shows why.
* Statements, saved monthly exports and monitored daily totals may have different dates or accounts. Never substitute one for another or silently add them. A signed preview authorizes no monthly write.
* A new owner can select a UTF-8 daily CSV with the exact columns `date,scope,unit,amount`. The browser checks the shape and suggests terms. Confirm one account, the approved budget, the full cycle and complete UTC dates. The server validates the snapshot and budget together. A rejected start persists neither. Correct the source and reselect it. File bytes are not retained for retries.
* This remains a local demonstration. No new source connections, delivery guarantees, managed credentials or remote access.

## Repeat the checks

Use existing development dependencies. The [pre-implementation protocol](PROTOCOL.md) defines the comparison. Correction to its fixture description — Birch holds saved EUR bills and has no active budget. Use a **fresh disposable Cedar** for an empty workspace. Do not reset an existing demo to measure activation.

- Run `python3 -m unittest evaluation.events109.test_replay` and `python3 -m evaluation.events109.replay` for the event study.
- Run `python -m enterprise test enterprise.test_daily_review enterprise.test_watch_delay` in the disposable PostgreSQL test setup for roles, holds, stale revisions, chronology and cent boundaries.
- Run `python3 scripts/check_demo.py` for an isolated copy with fresh fictional roles, crash recovery, corrected bills and a separate daily CSV test. The latter exercises AWS and Azure previews, invalid accounts, missing dates, mismatched units, an invalid precision, server rollback, correction and the link back to recorded evidence.
- Run `python3 -m public.portable` and `node public/interactive.cjs` for the offline review. Run the existing release workflows for the full matrix.

## Independent simulation

The initial AI design review found that a saved comparison could dominate a newer, unrelated budget risk. The independent final AI reviewer scored the integrated iteration 19/20 for first impression, 14/15 for activation, 19/20 for decision, 14/15 for returning review, 15/15 for trust and 15/15 for access and craft. Activation used screenshots. The reviewer visited both roles and compared Cedar's USD 5,000 target with a one-week delay. Subsequent refinements clarify review dates, add heading examples and split direct bill access from the overview. No extra credit assigned.

Entering custom terms and a daily CSV from the empty authenticated workspace required six scripted actions instead of ten. Counts include file selection, changed fields, confirmations and submissions. Both confirmations remain mandatory. The first view now includes more financial context on some screens. These are synthetic checks, with no evidence yet about human comprehension speed, actual interruptions or time saved.
