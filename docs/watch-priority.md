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
