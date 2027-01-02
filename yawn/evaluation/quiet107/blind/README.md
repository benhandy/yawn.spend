# Independent synthetic replay, panel A

Frozen on Python 3.13 before access to the candidate or its results. From the repo root

```sh
D=evaluation/quiet107/blind
.venv/bin/python "$D/panel.py" | shasum -a 256
.venv/bin/python "$D/replay.py" . "$candidate" /tmp/quiet-A
```

Expected 2,400-line SHA-256
`8932817237234a11d64428e287d2fed1ed7e369325f3907e85ea3a7e6f50f63d`.
The script exports the pinned baseline and candidate locally, runs isolated
workers on the same histories, and adds `{"quiet_repeats":true}` only for
the candidate. A fourth argument of `'{}'` tests unchanged defaults.
No application services or customer data. This tests pure evaluation
and notification decisions only. Each worker receives a policy, current UTC
check time and submitted prefix before replying, with a reset bit between
cycles. No cycle IDs, family names, future observations or outcome labels
are sent. Terms and scheduled minimums are known up front. Prior rows,
result and transition state persist within each cycle. Identical snapshots
skip transition. Revisions to prior observations are confirmed corrections.
No acknowledgement, manual term changes or pauses are simulated.

Budgets are chosen before expenditure. The first 2,000 cycles vary length,
seasonality, ramps, shifts, spikes, batches, rollout reversals, low prevalence,
flat usage, scheduled commitments, units, cadence, missing reports and
revisions. The remaining 400 form 200 matched pairs with the same history
through the fork, followed by a slowdown or continuation. Pairs stress
ambiguity. They are correlated and overweight this pattern by design.
The mix is synthetic and cannot estimate customer prevalence or impact.

Each line of pairs.jsonl contains the complete case, UTC breach time,
two checkpoint traces, result digests and first-notice metrics. Check triples
are days from start, UTC hour, available row count. An optional correction
triple gives zero-based row, day of correction and earlier erroneous value.
All money and credits use exact decimal strings. First overrun is the
start of the first UTC day when corrected cumulative use strictly exceeds
the limit. Material means a close at least 110% of budget.

The primary hit is any projected-status notice in an overrun cycle,
including corrected, same-day or late notices. Compare first timestamps
within each matched overrun. Any loss or delay fails preservation, even if
another cycle improves. Report advance separately. Calendar leads 1/3/7
use date differences. Conservative 24/72/168-hour leads subtract the actual
check time from the start of the breach day. Negative means after that
boundary. FP counts within-budget cycles with a projected notice. FP notices
count all such messages. Repeats count projected messages after the first
per cycle. All notices include holds, corrections, recoveries and closures.
No notices are inferred from an active or actionable flag alone.

summary.json reports totals and overlapping slices. Result changes or
lost mandatory notices require review. Protect baseline missing, stale,
threshold, over and closed notices, all corrections, and first notified
threshold/exhaustion, urgent, due and shortfall flags within a cycle or
after correction. Break out removals with ongoing flags too. This check
does not prove every escalation edge. Use the separate focused tests for
state-machine behavior and mandatory triggers outside the panel.
