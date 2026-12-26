# Independent simulated holdout

The precommitted lock covers protocol, generator, synthetic panel and expected crossings. The independent runner was frozen separately before evaluation. After the candidate was identified, the timing addendum used the same panel without any alterations. Both pinned Git trees were archived into temporary directories. All results are synthetic. No live source, worker, account, customer or external delivery was involved.

Run from the source checkout root with Python 3.13, setting OUT to a fresh directory containing only the scripts, Markdown, lock, data, runner and timing manifests. The runner intentionally refuses to overwrite a scored folder.

```sh
python3 "$OUT/generator.py"
(cd "$OUT" && shasum -a 256 -c lock.sha256 data.sha256 runner.sha256 timing.sha256)
python3 "$OUT/compare.py" d135c65ad6c1f61989e01359d0900f93f3b1052b
python3 "$OUT/timing.py"
```

The primary and secondary frozen comparisons are in the candidate directory. Rows use signed lead in UTC service dates, with day zero on 14 February 2028. No advance is credited for a same-date warning. The opportunity field in the addendum counts a fresh projected status at least three dates before a strict settled crossing, including projections that were never emitted as notices. Simple pace flags extrapolate from the fresh prefix using either the entire cycle to date or the latest seven days (minimum three). They are raw flags without notification policy. Only the locked full alert comparison includes repeated notice burden. Material means settled use reaches 110% of budget. The near-boundary strata intentionally set budgets relative to realized synthetic totals. These synthetic rates do not estimate real-world prevalence.

The timing arm checks exact event-list equality against the frozen base after removing clock time. It assumes successful reads, immediate owner confirmation of corrections and a source read before a coincident watch check. Its assigned UTC release hour is a hypothetical availability condition. A missed slot sensitivity releases at 06:01 UTC. The denominator for read workload includes daily checks through day 38, even after cycle closure. First warning times are local simulated issuance times and do not measure message receipt or reaction. Timing was tested at the three-day policy only. Calendar coverage was also scored for the seven-day policy. The timing arm uses production rules and scheduling functions with an in-memory driver, not an end-to-end database or file-worker test.
