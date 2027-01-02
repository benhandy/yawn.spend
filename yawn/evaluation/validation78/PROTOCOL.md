# Prospective synthetic warning and freshness test

The evaluator prepared new fixtures, labels and scoring independently using
only the previous evaluation interface and the public calling contracts
supplied by the integration team. SHA256SUMS commits to their bytes before
candidate freeze. No application output was examined during preparation.
Withhold those files until the integration lead freezes the candidate.
Run archived 7744b3f and the frozen candidate in separate processes against
2027 validation first, then 2028 final holdout. No tuning between splits.
Document any interface repair against the original digest. Publish both runs.

Each split has 768 independent business simulations (48 per family, including
48 paired histories identical until a final-day shock or quiet close).
Lengths range from two to six weeks. Vary caps, thresholds, cadence, trend,
weekly shape, launches, pauses, spikes, sparse activity and exact boundaries.
Include on-time rows, delayed batches, outages, transient misstatements
and corrected rows. Feed only the information available at each UTC opening.
Freshness tolerance is zero. No acknowledgement or intervention is simulated.
These are stress scenarios. Paired histories are dependent. Rates do not
estimate a real deployment's prevalence, user behavior or avoided spend.

## Prespecified measures

* Truth uses final corrected integer cents. A breach strictly exceeds cap.
  Reconcile every accepted snapshot's observed crossing, threshold and
  exhaustion against its then-visible rows, including corrections and close.
  Count explicit over-limit actions on fresh open breaches separately. Verify
  candidate freshness against elapsed completed days, missing days, cutoff
  and closure. Count projected statuses on delayed data.
* Include every opening after day one up to and including the true crossing
  date, or the final day if unbreached. Empty and delayed feeds remain in
  denominators. Every cycle counts even with zero opportunities. Positive
  labels mean eventual breach. First lead counts calendar days to crossing,
  with zero for a signal at the start of crossing day. Exposure is the sum
  of positive final overages, missed when a cycle never signals.
* Primary signal is ongoing actionable risk (projected, threshold or over),
  using active on baseline. Include transient false actuals. Separately score
  projected actions below threshold, reached flags, raw projected or threshold
  statuses, new actionable risk notices and all new notices. Replay transitions
  on changed rows or evaluation, indicating changed history. Count all notices
  including holds through close separately. A repeat investigation proxy is
  each new actionable risk notice after the first in a cycle's advance window.
  This measures opportunities for work, never actual investigations.
* Report daily and any-in-cycle confusion counts, precision, recall, false
  positive rate among negatives, median first lead among detected cycles,
  changes of state across neighboring days, paired lost and gained warnings
  and lead shifts. Undefined ratios are null. Report results by family, feed,
  threshold, all material overruns (at least 10% over cap), and a prespecified
  observable subset. That subset requires three fresh snapshots with seven
  or more elapsed days, at least three days of lead and cumulative usage at
  least 110% of the time-proportional allocation. It selects sustained visible
  pressure and cannot stand in for all material cases.
* Compare outlook (fallback recent) to final total on fresh advance days with
  at least three observations and visible spend at or below cap. Use exact
  fractions before aggregation. Report USD MAE, signed bias, cap-normalized
  MAE and adjacent forecast movement as a fraction of cap.

Use final holdout as decision evidence. Goals are 100% observed breach
detection, >95% observable material cycle action recall, >90% daily action
precision, <10% daily action false positive rate, >40% relative reduction
in false action cycles, >50% relative reduction in repeat investigations
and >10% relative USD MAE improvement. Always report broader outcomes
including cycle precision and missed exposure even if a goal passes.
