# Sealed synthetic cycle evaluation

Use Python 3.13.2, standard library, Linux or macOS. Run from a scratch directory.
Set ROOT to the checkout and PANEL to this directory. Keep generated data outside Git.

```sh
python3 "$PANEL/sealed_cycles.py"
PYTHONPATH="$ROOT" python3 "$PANEL/score_cycles.py" validation > validation.json
# Run only after locking the final candidate.
PYTHONPATH="$ROOT" python3 "$PANEL/score_cycles.py" holdout > holdout.json
```

Validation spans January 2021 through December 2022. Final holdout spans January
2023 through December 2024. Freeze the generator, hashes, metrics and scorer before
any scoring. Validation may guide revision. Open the holdout once after the final
candidate freeze. Report any rerun and its reason. No external services.

Each split contains 480 independent fictional business-months. Each calendar
month includes two replicates of steady demand, variable slopes, a level change,
weekly patterns, an isolated extreme, intermittent activity, temporary projects,
correlated volatility, late surprises and compound effects. The cap is set before
daily cents are sampled. The corpus models uncertainty, not customer prevalence.
Generation uses floating point for synthetic draws only. Stored cents, forecast
comparisons and baselines are exact. Floating point summaries are descriptive.

At each UTC day start use only the prior completed dates, including zero charges.
Require at least three days and at least one remaining day. Stop after the first
strict overrun. Equality is exhaustion only. The actual-use threshold of 90%
does not define a forecast warning. Count cycles with no opportunity separately.
Compare projected final USD strictly above cap with final USD strictly above cap.
Use outlook_exact, falling back to projected_exact. A missing forecast fails the
run. Add actual spend to remaining days times the mean of the most recent up to
seven completed days, or all completed days, for the two controls.

Primary comparisons use pooled prefix recall, precision and false-positive rate
with raw counts. Report mean absolute final-total error in dollars and as a share
of cap, mean absolute adjacent revision as a share of cap and warning flip rate.
Assign adjacent pairs to the later forecast. Count any warning per eligible cycle
as a cycle alert. Report missed overrun cycles, total and missed final excess USD
once per cycle, false alert cycles and median first-warning lead among detected
overruns in whole days (crossing today gives zero). Repeat within each family and
each remaining-days interval, counting only warnings inside the group. Cycle
totals across horizons overlap. Undefined ratios and medians are null. Do not
infer preventable losses, statistical independence of daily observations, causal
impact or real-world reliability. Report trade-offs without choosing a winner
by a post-hoc composite.
