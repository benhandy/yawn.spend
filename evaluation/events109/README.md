# Is a completion event enough to close a warning?

Design fixed before running. This isolated counterexample study cannot authorize any
production change. It uses synthetic USD histories only. The previous 4,800-cycle
panel remains separate and unchanged.

Replay 24 parameter groups, each with the same 28-day budget across nine futures.
A job costs six to nine ordinary days. The budget allows that job once plus half an
ordinary day. Replicate across event visibility lags, start dates, ordinary rates
and thresholds. Compare the status quo against using one matched completion as
context for the existing conditional workload estimate. Revoke the comparison on
an observed restart, new attempt, cancellation, ambiguous line, conflict, correction
or expiration. Preserve the original forecast and alerts. No assumption of cost
savings, provider authentication, or independence of the replicated futures.

At each 06:00 UTC check use only received execution events and posted charges.
Bill revisions can arrive after completion. A line needs an exact account, service,
job, run, unit, usage interval and stable charge reference. A timestamp or amount
alone cannot allocate a shared charge. A schedule is a plan, never proof of a run.

Score above-limit estimates against final corrected cost, counting over-budget
estimates separately on both sides of the limit. Count primary projections,
eligible first warning cycles, repeats and all simulated notices separately.
A warning is a projected or threshold notice while both known and ultimately
settled usage through yesterday are within budget. Time to breach is measured
in UTC dates. Test withholding only a first nonurgent projection where an
observed completion would suggest the bill fits. Hold all later notices fixed.
Require zero lost or delayed genuine warnings, lost escalations, additional false
cycles, false notices or repeats, and no change in financial facts. Any failure
rejects suppression. Passing this sensitivity alone would require a fresh blind
panel and a full stateful replay before considering a policy change.

## Result

**Keep every warning.** In group 0 a job completed on May 11 at noon and the
completion arrived at 14:00. A matching $1,200 charge posted at midnight. At
06:00 on May 12 the conditional close was $6,800 against a $6,900 limit. One
history closed at $6,800. In another a $200 adjustment posted on May 16 for
the same job and took the final bill to $7,000. All visible data through the
May 15 check was identical. Suppressing the first warning in the second case
would have delayed review.

| Synthetic metric | Count |
| --- | ---: |
| Cycles / sampled checks / billing revisions | 216 / 5,400 / 120 |
| Eligible estimates / available completion comparisons | 4,760 / 648 |
| Above-limit estimates on within-budget cycles, original → conditional when available | 72 → 56 |
| Above-limit estimates on overrun cycles, original → conditional when available | 1,136 → 1,056 |
| Warned overrun cycles / warned within-budget cycles | 144 / 72 |
| Eligible projected or threshold notices on those cycles | 440 / 144 |
| Eligible repeats across both outcomes | 368 |
| All projected notices / all local messages including updates | 512 / 776 |
| First notices withheld in the sensitivity, overrun / within-budget | 80 / 16 |
| Genuine detections delayed / lost | 80 / 0 |
| Within-budget cycles no longer warned | 0 |

The original first warning led all 144 breaches by at least three UTC dates.
Every within-budget case later reached a threshold. Removing a projected
notice did not eliminate a single flagged cycle. These are deliberately hard
pairs, not a prevalence estimate or a new blind evaluation. Messages represent
simulated decisions only. Real interruptions, delivery times, human responses
and preventability were not observed. No alert policy or source support changed.

The generator varies completion receipt lag (2, 18 or 58 hours), with one
ordinary posting per complete day. Future execution records cannot move an
earlier check. A second run may appear in execution logs before billing or
after its charges post. Scheduled, cancelled and shared work cannot establish
a unique finished job. Any billing correction ends the comparison for the
rest of this synthetic history. The panel tests one exact job in one fixed
fictional account. It is not a provider ingestion adapter.

Run from the repository root with Python 3.11 or later.

```sh
python3 -m unittest evaluation.events109.test_replay
python3 -m evaluation.events109.replay
```
