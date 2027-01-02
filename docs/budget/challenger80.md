# How much of the spreadsheet lead survives equal evidence?

The [published discovery study](../../yawn/evaluation/discovery79/README.md) is development material.
These 1,920 synthetic cycles helped shape the experiments. They cannot establish
generalization, savings, delivery reliability or commercial demand.

**The original 72-warning advantage disappears under equal freshness alone.**
The original spreadsheet used every available contiguous prefix of at least
three days, even after publication fell behind. The workspace withheld stale
projections and also honored actual thresholds. Equalizing both conditions
leaves a difference of six useful warnings, with 26 additional investigations
for the spreadsheet. Those totals conceal important differences by workload.

## Reproduce from `yawn/`

Use the enterprise Python environment and a checkout with the two historical
commits in [the protocol](../../yawn/evaluation/discovery79/PROTOCOL.md). Reuse the
trusted scratch directory from that replay if already available. The diagnostic
imports the archived candidate from it. Use a new directory for a clean run.

```sh
scratch=$(mktemp -d)/run
GIT_DIR=$(git rev-parse --absolute-git-dir) sh evaluation/discovery79/replay.sh "$scratch"
.venv/bin/python -m evaluation.diagnose80 "$scratch"
.venv/bin/python -m unittest evaluation.test_challenger80
```

The replay checks fixture digests and reproduces both published reports.
The diagnostic reads the released holdout daily inputs and first-event times,
rebuilds selected decisions with the archived engine and checks population
and endpoint counts. All new projections receive only the then-accepted
prefix, cycle length, budget and configured allowance.

## Paired decisions

Useful means that an action plus simulated delivery and personalized response
would finish strictly before breach. A false cycle means any action before
close on an account ending at or under budget. A mandatory threshold reminder
can count as false here even when it is appropriate under the owner's policy.

| Endpoint | Both | Workspace only | Spreadsheet only | Neither |
|---|---:|---:|---:|---:|
| Useful, original | 420 | 41 | 113 | 291 |
| False, original | 168 | 118 | 83 | 686 |
| Useful, matched | 427 | 34 | 40 | 364 |
| False, matched | 260 | 26 | 52 | 717 |

* Original pace delivered 533 useful and 251 false. Requiring fresh evidence
  produced 460 and 220. Of 113 original pace-only successes, 73 depended on
  stale evidence and 40 had timely visible workspace risk without timely
  escalation. No case in those 40 required a new numerical model to see risk.
  Adding configured fresh actuals to pace gained seven useful actions and
  92 false cycles. Exact-cap cycles alone had 63 workspace actions versus ten
  original pace signals.
* Escalating every visible workspace risk would raise useful signals from
  461 to 520 and false cycles from 286 to 357. Among these extra 59 positive
  and 71 negative cycles the first deferral cited fewer than ten days in
  41 and 55, respectively, insufficient margin in 15 and ten, and projection
  disagreement in three and six. These are first reasons, not causal effects
  of removing each rule. Allowing fresh cumulative pace on days one and two
  adds just 12 useful signals and 34 false cycles over fresh pace alone.
* The workspace beat original pace 45 to 30 on rollout and 22 to 15 after
  credits ran out. Five-day bursts produced 19 false workspace cycles versus
  ten with pace. Sparse workloads reversed that tradeoff at six versus 33.
  Perfect clipping still produced 66 false workspace investigations.
* On 141 overruns the workspace had lower absolute error summed over common
  forecast days and neither policy gave useful notice. Another 14 had lower
  workspace error yet only original pace gave useful notice. Across 89 cases
  where both signaled before breach but too late to act, 21 had both numerical
  estimates above budget and within 10% of final spend at the last fresh
  eligible forecast. Accuracy near the end cannot recover lost response time.

## Where intervention time ran out

Walk each of the 865 overruns to the first stage that failed to finish before
the event. Use the third charge for minimum history, the latest publication
of the first three, 20 minutes to availability, then the 04:00 UTC ingestion
of a contiguous prefix. Validation is instantaneous by assumption. The panel
has no earlier fresh actual threshold events. Once an action occurs, apply
the original queue, investigation, approval, execution and propagation shares.
No receipt or human response was measured.

| First loss | Cycles |
|---|---:|
| Third occurrence | 0 |
| Publication | 40 |
| Availability, ingestion and validation | 0 each |
| Fresh eligible evidence | 108 |
| Visible risk | 108 |
| Prioritization | 9 |
| Delivery | 4 |
| Queue | 14 |
| Investigation | 26 |
| Approval | 38 |
| Execution | 31 |
| Propagation | 26 |
| Completed in time | 461 |

This funnel assigns a deferred projection that eventually escalates to the
stage where time expired. It consequently differs from the earlier 59-cycle
counterfactual. Across 51,243 pre-event days the 17,661 abstentions split into
14,859 absent or behind, 2,780 fresh with too little history and 22 already
over on then-visible amounts. Prioritize coverage restoration and earlier
review of persistent pressure. A reporting gap deserves its own notice and
cannot count as a successful financial prediction.

## Frozen offline challengers

The [experimental module](../../yawn/evaluation/challenger80.py) accepts complete,
fresh, validated, nonnegative daily integer cents. The caller must verify
coverage, provenance and currency, preserve actual thresholds and breaches,
and own notification state. No default or historical policy is changed.
The methods abstain outside three or more completed days before close.
All return observed spend plus remaining days times an exact fractional rate.

1. **pace_guard** caps a solitary maximum at twice the next highest observation
   for rate estimation only. The original charge always counts in recorded
   spend. With just one nonzero day the assumed future rate becomes zero,
   which can understate a genuine launch.
2. **level_shift** starts with the same rule. From day five, give the last
   seven available days twice the weight of the whole cycle. Instead use the
   latest two-day mean if both exceed the prior up-to-seven-day range and
   125% of its mean, or both fall below that range and half its mean.
   Otherwise use the last three-day mean if all three exceed twice, or
   fall below half, the preceding history's mean. Temporary sprints can
   look like a permanent change.
3. **trend_guard** adds a fallback from day eight when no shift was selected
   and no outlier was capped. Compare two consecutive equal blocks of up to
   seven days, each as long as half the history allows. Require a rise above
   20% and every day above half its own block mean. Add the increase in means
   to the recent block mean, prorating the increment if less than one block
   remains. Growth stops there. A sudden reversal can still make this too high.

All three request investigation only on a strict projected overrun plus at
least one of the following conditions. The prior prefix at cumulative pace
already projected over, the estimated crossing falls within today's UTC day
plus the allowance, or the estimate clears a margin. The margin is 10% before
day seven and 5% thereafter, raised to 25% when cumulative pace is below cap.
These are exploratory policy choices. They do not imply probabilities.

## Development comparison

Fresh evidence and actual thresholds apply throughout. The simple methods
trigger at or above budget. The workspace retains its original rules. Mean
absolute error uses the same 33,582 fresh eligible pre-event observations,
rounded to whole USD only after aggregation.

| Method | Useful | False cycles | MAE USD |
|---|---:|---:|---:|
| Published workspace | 461 | 286 | 12,628 |
| Cumulative pace | 467 | 312 | 13,743 |
| Recent three days | 521 | 358 | 13,526 |
| Recent seven days | 505 | 332 | 12,995 |
| pace_guard | 463 | 290 | 13,603 |
| level_shift | 489 | 310 | 12,604 |
| trend_guard | 504 | 312 | 12,363 |

These trials informed outlier handling, confirmation margins and change
detection. Trend guard improved useful notice by 7.9% against matched pace
at equal burden. It missed the 10% target even on development data and
trailed both recent averages on useful count. Keep the production policy
unchanged pending independent evidence.
