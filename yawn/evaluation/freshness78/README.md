# When could a reviewer have known?

This is an open synthetic sensitivity test. It measures the effect of delays on two
invented bills. The 80 combinations reuse those same two paths. Their proportions
cannot estimate customer accuracy, typical provider latency or actual savings.

```sh
.venv/bin/python -m evaluation.freshness78.replay > /tmp/freshness78.json
YAWN_TEST_DB=test_fresh78 .venv/bin/python -m enterprise test enterprise.test_freshness enterprise.test_ingest
```

The replay is offline and needs no database. The second command uses the
repository's disposable local PostgreSQL cluster. It exercises real file reads,
normalization, holds, retries, rollback, permissions and acceptance. No real
account, credential or network request is involved.

## Reading a timestamp

All event times are UTC. For the workspace, the last accepted day is inclusive.
Its exclusive end is midnight the next day. Lag counts missing **closed** days
inside the contract, capped at its end. Today's partial day contributes neither
usage nor a missing day. This check trusts the supplied day totals and the
owner's assertion of completeness. It cannot detect unreported charges within
an otherwise complete-looking day.

- Provider publication time is unknown for local exports. A file modification
  time can reflect a copy or a clock error. It never establishes publication.
- The source check time records a local attempt. A successful match can be a
  duplicate, with no change to accepted evidence. The worker timestamps the
  logical operation, without separately timing disk access or transaction commit.
- Acceptance time belongs to the reviewed revision. An unapproved correction
  cannot move it. Older snapshots without explicit acceptance retain unknown time.
- Evaluation time records the last successful budget check. A note, acknowledgment,
  failed poll or repeated download cannot extend coverage.
- A local notice is a simulated review event. Delivery, receipt, human response,
  provider enforcement and avoided cost remain unmeasured.

Current coverage alone says nothing about sufficient forecast history. A nonzero
tolerance permits a conditional estimate across missing days while the coverage
remains delayed. A stale estimate stays withheld. Actual threshold or excess
evidence can still require attention. Closing a cycle requires all its days.

## Controlled experiment

Both cycles start on 20 February 2028, span leap day and close after 21 UTC
days against USD 1,000. One path spends USD 20 for seven days, then USD 100 for
fourteen, ending USD 540 over. The other spends USD 20 every day except USD 800
on day 15, ending USD 200 over. Integer cumulative totals independently locate
the first day strictly over budget. Only released observations reach the
forecast and local priority functions.

The model polls at 01, 07, 13 and 19 UTC through eight extra days for recovery.
This is an experimental grid, independent of the selectable worker intervals.
Fixed delivery delay starts at day close. Availability for a complete snapshot
requires every preceding day. Out-of-order days create a hold until the gap
closes. The correction case initially reports USD 20 per day during the affected
window and permits owner confirmation two hours after discovery. Other changed
snapshots are accepted at read time. The outage cases skip the same eight days
of checks to isolate loss of availability. They model the impact of interruption,
permission failure, rate limiting, incomplete pagination and worker downtime.
They do not emulate transport protocols or retry timers.

Lead is measured to **the start of the first over-budget day** since the
transaction time is unknown. Projection is the first projected-risk result.
Notice is the first local notice on a projected-risk result. The replay assumes
no acknowledgment. Remaining exposure sums only full days after the notice,
using the fictional future solely for scoring. It can include committed costs.
A missing warning leaves no identified opportunity in this measure.

| Publication delay | Strict projection lead | Strict notice lead | Notice lead allowing two missing days |
|---|---:|---:|---:|
| 0 or 1 hour | 119 h | 95 h | 95 h |
| 6 hours | 113 h | 89 h | 89 h |
| 12 hours | 107 h | 83 h | 83 h |
| 24 hours | — | — | 71 h |
| 48 hours | — | — | 71 h |
| 72 or 168 hours | — | — | — |

The table covers the sustained increase. At zero delay, USD 900 falls on full
days after the notice. The first confirmed overage is readable at 01 UTC the
day after crossing. Variable delay gives 89 hours of strict notice, weekend
batching 95 hours. A permanent gap prevents even confirmation. Late backfill,
an eight-day stale download and the correction arrive too late for advance action.
The abrupt shock gives no advance projection even with immediate publication.

Of 80 combinations, 16 yielded a timely notice, 24 lost that opportunity versus
the same immediately available path and 40 had no timely baseline signal. A
timely projection without timely notice would be classified separately as
deferred. A lost opportunity can reflect a safety hold. Relaxing the hold can
increase prediction error, and these examples provide no basis to change the
default. The JSON includes individual times, lead, coverage age, exposure and
event counts. Counts can overlap, for example a duplicate can also be stale.
