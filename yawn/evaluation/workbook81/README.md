# A finance workbook for the matched review

This exercise uses two unrelated fictional businesses. The Aster provider accounts have one USD charge per day. Cedar has one USD compute account. The workbook never adds the businesses or the revisions together. Keep the solution, this page and [controls](controls.json) away from participants.

## Reproduce from the repository root

```sh
# Standard library only. Read the committed evidence and recompute the controls.
python3 evaluation/workbook81/verify.py

# Build both workbooks, exercise reopened copies and inspect the saved files.
bash evaluation/workbook81/run.sh ../../outputs/customer81 --as-of 2026-12-24

# For a live local rehearsal, reset the demo and regenerate the whole packet together.
bash evaluation/workbook81/run.sh ../../outputs/rehearsal --as-of "$(date -u +%F)"
```

Use a dedicated output folder. Rerunning replaces its generated files. The default reference date is 24 December 2026. Changing it shifts the two Cedar cycles together and leaves Aster's historical exports alone. Keep the UTC cutoff fixed for each trial.

Building uses the Codex bundled runtime with Node, Python and `@oai/artifact-tool`. The tested bundle was 26.1221.11919. Set `WORKBOOK_RUNTIME` to its `dependencies` directory if needed. This runtime is optional for the source check and for using a generated XLSX. No installation, external connections or macros are needed by the workbook. The generator copies the existing three [Aster exports](../../examples/enterprise-v1/README.md), checks the five Cedar fixtures against the practice terms and writes numbered duplicates under `packet/blind`. The named files in `packet` are for automation.

## How to use it

- Give the preparer **participant.xlsx** and one file at a time using the [exercise cards](../../docs/customer81/tasks.md). Enable automatic recalculation. Start with only Aster's previous cycle and Cedar's close populated. Give all methods the same numbered Cedar files 1 to 5 in order. Keep the directory listing, subsequent bills, prior attempts and solution out of sight. The file numbers correspond to close, delayed, current, duplicate and corrected.
- Start on Summary. START.HERE shows the paste ranges. Paste values only in the amber source blocks, without headers. Dates must be spreadsheet dates for Cedar. Aster also accepts YYYY-MM-DD text. Preserve file order and include Aster's Total line. When repeating, work on a copy, clear only the old input block and keep the earlier file with its decision.
- **benchmark.xlsx** is the completed facilitator copy. Providers ranks 21 provider and weekday combinations, traces the largest positive change to four source rows, then follows it into the next cycle. Ties show the first in source order and highlight every tied maximum. The row checks enforce the fixed Aster export order and dates. A mismatch holds the comparison.
- Forecast uses a 30-day cycle, a $180,000 approved budget and a 90% observed-spend alert. A submitted day needs one nonnegative USD amount to cents for the specified account. Fresh evidence requires coverage through yesterday. After at least seven complete days, add the remaining days at either the full-cycle mean or the last seven days' mean. Round the projected total once to cents. A delayed file retains the observed subtotal. A repeated date holds that version. Neither substitutes a zero.
- Inspect Forecast rows 38–68 before accepting a correction. The two versions must cover the same dates. Record the chosen export, responsible role, decision and next review in Decisions. Filter by business and reopen the original file for the earlier assessment. Accepting a revision is a human action. All versions remain visible. The table reserves 14 entries per copy. Archive the copy before rolling to the next cycle.
- This is a bounded finance template for the supplied column order and row limits. It cannot authenticate a file, enforce a provider limit, protect against someone overwriting formulas or provide an immutable audit log. It covers one 30-day prior close and four later snapshots, plus three fixed 28-day Aster closes. Use the source blocks as specified. Changing the Aster calendar or adding providers requires remapping.

## Matched results and comparison

| Evidence | Independent answer | Where to check |
| --- | --- | --- |
| Aster February and March | $248,000 to $312,000. South +$78,000, North −$9,000, Harbor −$5,000. | Providers rows 8–17. Printed totals agree to the cent. |
| Aster investigation | South Tuesdays +$43,000. Row 50 alone +$18,000. Obtain usage and rate records for 17 March and 17 February. | Providers rows 22–27 and both source files. No workload or causal attribution. |
| Cedar prior close and delayed file | $162,000 prior close. Current subtotal $71,500 with two days overdue. Withhold estimates. | Forecast columns C and D. |
| Cedar latest 14 days | $87,500 spent, $92,500 left. Estimates $187,500 and $215,500. | Forecast column E. The recorded alert threshold remains unmet. |
| Cedar revisions | Reject repeated day 8. Verify row 9 changed from $8,000 to $7,000. Revised $86,500 leaves $93,500. Estimates $185,357.14 and $212,214.29. | Forecast columns F and G, row 45 and original CSVs. This is a billing correction. |
| Aster following close | $291,000. South −$23,000, North and Harbor +$1,000 each. | Providers columns E and G. A lower bill cannot establish savings. |

The workbook reproduces the supported financial answers. The comparison turns on work outside the arithmetic.

| Method | What the rehearsal can show | What to measure with people |
| --- | --- | --- |
| Maintained spreadsheet | Both pace estimates, ranked changes, correction detail, dated notes and controls. | Time maintaining mappings, verifying paste ranges, agreeing versions and reopening prior evidence. Count template setup separately. |
| Native reference | Simulate a 90% recorded alert by comparing each Cedar subtotal to $162,000. The prior close reaches it. Neither valid current version does. Supply the same raw exports and calculator. | Reconciliation across sources, the buyer's actual capabilities and the cost of maintaining alternative thresholds. No live vendor was tested. |
| yawn.spend | Compare the same Aster evidence and the two common Cedar pace estimates. Exercise the duplicate hold, unconfirmed correction, explicit acceptance and brief with [the product replay](../../research/matched.cjs). | Preparation before upload, recovery, permission boundaries and retrieval after a handoff. Score any additional outlook separately. |
| Native plus yawn.spend | A silent recorded threshold and an above-budget projection can both be correct. Retain the provider control. | Duplicate review work, disagreements and whether someone can act in time. This is a scenario, without a live integration. |

For the spreadsheet, a manual path assumes six range pastes after setup, four Cedar and two Aster, plus a source check per paste. Add opening, switching, notes, saving, correction review and reopening separately. These are task assumptions. Count actual actions and assistance using the exercise protocol. No human completion times, productivity gain or payment evidence follow from the rehearsal.

## Verification boundaries

`verify.py` independently reads the fictional exports with the standard library. It uses Decimal for amounts, date-derived weekday groups and forecast totals. The saved-file check examines workbook structure, opening tab, panes, fonts, validation, conditional formatting, cached errors, formulas and all 63 provider-weekday balances. `build.mjs` reopens both workbooks in Artifact Tool. It exercises missing and zero values, changed dates and units, stale evidence, overprecision, threshold boundaries, a changed leading provider, a new day, a new close and a rolled cycle. The participant replay pastes each new export into the reopened copy. Test mutations are discarded.

One local run on 24 December 2026 recorded 16.48 ms for the current Aster bill, 2.65, 4.17, 2.79 and 4.24 ms for Cedar files 2–5 and 13.59 ms for Aster's following bill. Each value covers only the in-memory range write and recalculation of already parsed data. The run excludes file opening, rendering, human actions and review. See `.xlsx/replay.json` for the latest local sample. Comparing those numbers directly with browser elapsed time would be misleading. Sheet previews and inspection logs are in `.xlsx/`. Native desktop Excel was unavailable, so confirm application-specific rendering and recalculation before supervised sessions.
