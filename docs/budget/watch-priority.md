# Budget review priority

## Current behavior after a reporting gap

After an overdue evidence hold, with zero tolerated lag, the first restored forecast can justify earlier review. Require at least four complete days and both the selected outlook and recent pace to cross within the coming week. This extra check continues for the rest of the cycle. The estimates can be the same projection. Either path alone still triggers the existing three-day urgent rule and the owner’s response window.

An overdue check still withholds the forecast. During a hold, retain escalation marks for an open review without carrying the old projection into the new result. Restoring fresh data clears any acknowledgement of the hold. An unchanged risk stays visible without a duplicate interruption. New urgency, exposure increases, threshold crossings, confirmed corrections and changes to financial terms retain their independent rules. Pauses reset review memory.

See [the independent synthetic comparison](../../yawn/evaluation/intermittent89/README.md) for timing, repeated notices and the missed coverage target. The historical rules below describe prior releases.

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

From `yawn/`, use the local Python environment with enterprise
dependencies installed. The two snapshots use the same script, with only
the imported release changing. The replay does not start Django services
or read a database.

```sh
root="$PWD"
scratch=$(mktemp -d)
for ref in 7744b3f bea0e4c; do
  mkdir "$scratch/$ref"
  git -C .. archive "$ref" | tar -xf - -C "$scratch/$ref"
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
hypothetically perfect forecast. See the [published breakdown](../../yawn/evaluation/forecast76/OPERATIONS.md).
A few early volatile readings, single-estimate spikes and temporary
returns below the limit are reasons to watch before interrupting. Waiting
can also miss a genuine jump. Development considered history windows
from seven through eighteen days and agreement margins up to 30%, using
both released splits. Only fresh independent data can assess transfer.

## Response window extension

Candidate bce05b7 adds an optional planning preference to the rule above.
Use 0–14 whole UTC calendar days, default 3. Count weekends and holidays.
The export contains complete UTC days. A business-day SLA, a local billing
midnight and a specific hour of crossing all need information this monitor
doesn't have.

Subtract the requested days from the earlier projected overrun under the
primary outlook or recent pace. Ignore stress paths. This gives a date to
start investigating, distinct from the calculator's last date to change
spend. At or after that date, promote an unreviewed projection even if
only one estimate crosses. A missed date calls for checking current usage.
Never treat the elapsed part of today as a complete financial observation.
When reporting lags within the allowed tolerance, the calculation still
uses today's date and the advice requests a refresh. Once the tolerance is
exceeded, withhold the plan and preserve any recorded breach.

An existing review stays open. With a response time longer than three
days, first entering that window prompts review once, even after an earlier
acknowledgement. For example, a projected crossing on the 16th with seven
days for approvals calls for review on the 9th. If the crossing holds,
the urgent reminder follows on the 13th. A single check issues at most
one notice, even when both dates have passed.

Changing the preference alone does not
clear its acknowledgement. The first urgent crossing within three days
still escalates even after an earlier response notice. Selecting zero
days means immediate response capacity, with all urgent safeguards intact.
Historical snapshots retain their original financial results.

### Development comparison

Run `.venv/bin/python -m evaluation.response_replay` from the repository
root. This uses only the released validation split from #78, with delays,
corrections, original thresholds, zero lag tolerance and separate histories.
A cycle counts once, on its first actionable financial notice before the
crossing observation or close. Exclude evidence reminders. Include
threshold notices even if the cycle finishes within budget. Count the
difference in UTC dates to the first actual overrun, assuming processing
at midnight. Same-day notice earns zero days. No delivery time is measured.

| First notice on synthetic cycles | Default 3 days | Requested 7 days |
|---|---:|---:|
| Detected among 365 overruns | 299 | 309 |
| At least seven days available among 365 overruns | 162 | 211 |
| Notice among 403 cycles within budget | 157 | 179 |

The longer window moved 75 matched overrun notices earlier and lost no
previously detected cycles. It bought seven days of warning in 49 more
cases at the cost of 22 more investigations on cycles within budget.
This supports offering a choice while retaining the default. It cannot
establish avoided spend or actual approval capacity. No new forecast was
fitted. The specific question here was whether changing *when to review*
could recover useful lead given identical projections. See the earlier
[forecast diagnosis](forecast-diagnosis.md) for model comparisons.
