# Budget review priority

## Development protocol

Compare against the notification transition at 7744b3f on the original
chronological panel at its sampled cutoffs and on both previously published
forecast76 splits. These are development data. Use the existing evaluator,
same policies and exact snapshots, one independent transition history per
cycle, without acknowledgement or correction. Count open prefixes with at
least three reported days and no recorded overrun. A hit means an active
review notice before a strictly over-budget close. A false cycle closes
within budget after at least one such notice. Include actual threshold
notices in this operational measure, even though the underlying threshold
fact is correct. Repeats count every subsequent active notice in that cycle.
Also report median days from first notice to breach among hits. Zero gives
no full day to intervene. Compare matched leads and missed cycles, since
delaying all notices can improve false alerts at the expense of useful time.

Aim for 40% fewer false cycles and 50% fewer repeats with high recall.
Keep every active warning visible, protect holds, corrections, changed terms,
first urgent crossing, actual threshold, exhaustion and overrun. Use only
current evidence and past state. No changes to forecasts. Investigate
short-history noise, conflicting estimates, recurrence after temporary
clearance and fine-grained escalation bands. Lock the candidate before
independent evaluation. No tuning against unreleased outcomes.

## Frozen decision rule

Candidate bea0e4c. The existing evaluator supplies the exact amounts, UTC
horizon, onset of urgency and all active states. The priority step neither
changes a number nor clears a warning. “Watch” keeps the risk visible
without requesting immediate action. “Review now” is an actionable state,
which can persist after acknowledgement. A fresh outbox item is indicated
by a nonempty notice. An inactive update can also carry a recovery notice.

A first urgent forecast (crossing by today plus three days), threshold,
exhaustion or breach calls for review immediately. A week of constant daily
amounts or exact acceleration also qualifies when the outlook crosses.
Otherwise require ten complete days and either a trend projecting over
budget or both estimates at least 15% over. The latter two estimates may
use the same projection. The cutoff is an engineering choice, with no
probabilistic interpretation. Earlier or weaker signals remain visible.

Preserve independent high marks across temporary recoveries. Notify again
on first primary risk after a pace-only review or when either risky
projection advances three 10%-of-budget bands from its notified mark.
Gradual rises accumulate. The first threshold, exhaustion and urgent
window still reopen review. Simultaneous triggers share one notice.
Changed financial terms and confirmed corrections reset memory, as do
interruptions for stale evidence or pauses. Acknowledgement alone never
changes the calculation. Historical events retain their recorded notices.

## Reproduce

From the repository root, use the local Python environment with enterprise
dependencies installed. The two snapshots use the same script, with only
the imported release changing. The replay does not start Django services
or read a database.

```sh
root="$PWD"
scratch=$(mktemp -d)
for ref in 7744b3f bea0e4c; do
  mkdir "$scratch/$ref"
  git archive "$ref" | tar -xf - -C "$scratch/$ref"
  (cd "$scratch/$ref" && PYTHONPATH=. "$root/.venv/bin/python" \
    "$root/evaluation/priority_replay.py") > "$scratch/$ref.json"
done
.venv/bin/python evaluation/priority_compare.py "$scratch/7744b3f.json" "$scratch/bea0e4c.json"
```

## Results on released development data

Each cell gives baseline → candidate. Lead and paired delay are in days.

| Panel | Hits | False cycles | Repeats | Median lead | Median paired delay |
|---|---:|---:|---:|---:|---:|
| Original, 7 overruns in 12 | 6 → 6 | 2 → 1 | 6 → 0 | 19.5 → 16.5 | 0 |
| Validation, 242 in 480 | 238 → 237 | 105 → 61 | 999 → 461 | 18 → 10 | 7 |
| Prior holdout, 243 in 480 | 243 → 240 | 115 → 62 | 1024 → 455 | 18 → 9 | 7 |
| Pooled forecast76, 485 in 960 | 481 → 477 | 220 → 123 | 2023 → 916 | 18 → 10 | 7 |

False cycles fell 44.1% and repeats 54.7% in the pooled synthetic data.
Recall fell from 99.2% to 98.4%. Four additional missed cycles comprised
three isolated outliers and a late surprise. Among the same 477 detected
overruns the median delay was seven days. An operator needing long
procurement lead times could reasonably prefer earlier review. These
figures cannot establish customer preference, avoided spending or future
performance. The original monthly peak still lacked advance warning.
The shutdown still drew an alert before the change was observable.

A threshold alone occurred in 86 eventual non-overrun cycles when
counted independently, so meaningful interruptions remain even for a
hypothetically perfect forecast. See the [published breakdown](../evaluation/forecast76/OPERATIONS.md).
A few early volatile readings, single-estimate spikes and temporary
returns below the limit are reasons to watch before interrupting. Waiting
can also miss a genuine jump. Development considered history windows
from seven through eighteen days and agreement margins up to 30%, using
both released splits. Only fresh independent data can assess transfer.
