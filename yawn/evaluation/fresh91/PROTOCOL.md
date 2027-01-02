# Local polling and warning consolidation

Keep the frozen 400 histories, member-confirmed plans, zero tolerance, 219 overruns and three-day rule from [the original evaluation](../commitments90/PROTOCOL.md). Replay the same snapshots under two publication clocks.

1. Original provider delay, including gaps and corrected releases. This is the primary calendar.
2. Separate timing sensitivity with fixed provider delay removed, retaining the gap and correction intervals, like the previous faster diagnostic.

Within each release day, publish an immutable cumulative snapshot between 00:01 and 23:30 UTC using a deterministic SHA-256 of case ID and release day. Assume a running worker, daily checks at 12:00 UTC starting at setup, immediate owner approval for valid corrections, atomic files and no other errors. Compare ordinary polling with catch-up on identical files and timestamps. Measure time to read, early and lost cases, all raw projection repeats, within-budget investigations and local review threads separately. Count every projected escalation, even when grouped. Do not claim fewer financial warnings based on presentation. No future amounts or provider timestamps are available to the worker.

The original prior on-publication benchmark is 55 early and 160 raw repeats. Target above 80% of all overruns without additional repeats. Changing publication latency is diagnostic only. No customer or live provider evidence.

## Measured outcomes

Run `python3 -m evaluation.fresh91.verify` from the repository root. [Pinned results](expected.json) include total reads, superseded versions, lost early cases, within-budget investigations and the paired digest.

| Publication clock | Polling | Early / 219 | Raw projection repeats | All notices | Threads |
|---|---|---:|---:|---:|---:|
| Original | Daily | 55 | 123 | 4,974 | 1,565 |
| Original | Catch-up | 55 | 160 | 6,017 | 1,642 |
| Faster diagnostic | Daily | 204 | 430 | 6,625 | 1,999 |
| Faster diagnostic | Catch-up | 209 | 617 | 10,001 | 2,294 |

**Joint target missed.** Original coverage stays at 25.1%. Repeats equal the prior on-publication benchmark and exceed the paired noon poll. No early case was lost. The 95.4% faster result depends on removing persistent publication latency. Do not generalize it to the original releases.

The 95th percentile from publication to pickup on both clocks fell from 1,334 to 14 minutes. Daily polling missed 2,418 intermediate snapshots that had been replaced before pickup. They are excluded from pickup percentiles and never treated as accepted. Catch-up read all snapshots. The slowest pickup adding a day took 14 minutes. After full coverage, a correction could wait 1,423 minutes. The original calendar required 1,064,945 local read attempts with catch-up versus 13,813 daily. This opt-in trade-off is substantial on persistently late feeds.

Each history runs from setup through final publication pickup. The simulation applies the production scheduler and warning rules to valid snapshots in memory. It assumes exact worker timing and no manual acknowledgements. It checks the final outcome only after issuance. Thread counts group the complete simulated event stream without truncation, while the workspace groups the last 30 revisions. Each notice must occur exactly once in a thread. Neither grouped counts nor pickup delays measure human interruptions or provider-side improvements.
