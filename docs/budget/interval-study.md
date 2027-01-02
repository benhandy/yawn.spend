# Would an empirical range help?

Run the commands in this guide from `yawn/`.

Exploratory analysis of released forecast76 cases. Run `python3 -m evaluation.interval_study`.
At each horizon, take the empirical 90th percentile of absolute outlook error divided by
budget in the older split. Center a symmetric band of this radius around the point estimate
for the later split. No clipping or use of the later outcome when setting the radius.

| Segment | Days | Coverage | Mean width / cap |
|---|---:|---:|---:|
| 01-03 | 826 | 89.1% | 10.2% |
| 04-07 | 1365 | 91.6% | 26.1% |
| 08-14 | 2995 | 92.0% | 53.1% |
| 15+ | 6428 | 89.0% | 110.6% |
| all | 11614 | 90.1% | 78.7% |
| compound | 1001 | 66.8% | 84.9% |
| intermittent | 1162 | 84.3% | 78.3% |
| isolated_outlier | 1105 | 87.5% | 81.5% |
| late_surprise | 1185 | 91.1% | 78.4% |
| level_shift | 1100 | 82.1% | 81.3% |
| steady | 1228 | 99.9% | 76.6% |
| temporary_project | 1226 | 97.6% | 76.3% |
| variable_trend | 1252 | 97.6% | 75.4% |
| volatile | 1217 | 89.7% | 76.8% |
| weekly | 1138 | 99.4% | 79.5% |

Overall coverage hides 66.8% coverage on the compound family. With 15 or more days left,
the band spans more than the entire budget and can include impossible negative values.
Daily errors within a cycle are dependent. There is no distribution-free guarantee on
these synthetic paths or on a new organization. Do not ship this interval or call a
sensitivity range a confidence estimate. The stress panel separately evaluates fresh
eligible estimates and coverage holds. A stale observation receives no fresh interval.
