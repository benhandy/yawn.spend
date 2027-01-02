# What changed since the last decision?

Open **Budget** in a fictional workspace. Read the account, UTC dates and coverage first. Recorded costs and remaining allowance come from accepted days. The estimated close is a projection. Select any of the three figures to check it. A dashed forecast or scheduled minimum never establishes payment, savings or enforcement.

Owners can open **Record decision or follow-up**, choose a stage, enter the next check and optionally schedule a date. Saving sets the shared comparison point. Opening a review, saving a note and acknowledging an active warning are three distinct operations. None changes the provider’s limit. Only the acknowledgment action marks a warning as seen.

On return, a due reminder and the last decision are visible next to exposure. The link from Spending goes directly to the decision. Select **Check changes** to separate revised dates, additional days and net recorded movement. Follow the owner-note revision to its original daily totals. Open **Forecast math, scenarios & history** to compare the assumptions. Each export remains tied to the selected budget and source versions.

## Boundaries

- This is the latest shared owner decision, never an inferred last visit. No new tracking, per-user bookmark, schema, worker or retention rule. Without a note, the page says so.
- The comparison requires identical terms through the available history, the same note and all original dates. An interrupted comparison, changed policy or note outside the 30 most recent changes withholds the comparison. The note and its due date can remain visible. Archiving starts a new decision history for the next cycle.
- Recorded movement uses fractions over accepted amounts for one scope and unit. The latest correction table describes one replacement. The decision can span several replacements. A net change does not isolate cause.
- Saved outlooks are shown side by side only with current coverage, matching cutoffs and a baseline through the UTC day before the note. Display values and methods come from their own snapshots. The older forecast is never refitted. Delays, pauses and pending files keep their own status.
- **Monitoring & data freshness** has timestamps and worker controls. **Budget settings & cycle** contains the terms and archive control. **Warnings & revisions** retains the history, with notices restricted to the owner. A proposed correction still needs explicit confirmation. A held replacement cannot replace the accepted snapshot.

## Repeat the exercise

Use `python3 demo.py` in a clean checkout and choose Cedar Research. Follow the two practice cycles with the bundled files only. On the second cycle try the delayed export before the current one. Record a decision with today’s UTC date. Return as a reviewer. An owner can review revised totals after correcting one day in a fictional copy and confirming that correction.

The [predefined test](../../yawn/evaluation/return101/protocol.md) uses the same 14 days and scheduled floor as the [reading audit](../workspace/briefing.md). The [browser regression](../../yawn/enterprise/validation_check.cjs) separately uses the practice series without a scheduled floor, a confirmed correction to the final day after restart and a deletion check. The [budget guide](../budget/budget-monitor.md) covers the other inputs.

## Reading audit

At 390 × 844 in Chromium with reduced motion, the no-decision Cedar exercise went from 3,638 to 1,795 CSS pixels. Rendered main text fell from 362 to 193 whitespace-separated words and visible controls from 33 to 24. At 1440 × 900 the initial page went from 2,225 to 1,237 pixels. These measurements include the footer and content below the fold. The unchanged first screen matched both original screenshots. A due decision, a correction, an issue with the feed or a long account name can make the page taller.

The first AI reader rated the baseline 13/20. An independent reader rated the revised experience 18/20 after viewing both the no-decision example and a later corrected example with a decision. These were different tasks and simulated assessments. No human time saving was measured. The second reader found the mobile proof links crowded and the trend caveat too low. The final pass moved the caution to the headline area, enlarged link targets and added day-by-day comparisons.

Recorded amounts, the daily evidence, the due reminder and the warning require no extra steps. Opening the note editor or the lower-spend worksheet now takes one disclosure. Detailed forecast checks and inactive settings have an extra level. Select the estimated close for a direct route to the calculation. Schedule problems open the monitoring controls automatically.
