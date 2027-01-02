# Was the warning early enough?

Run the commands in this guide from `yawn/`.

In **Budget → Forecast record**, check the issue time, evidence cutoff, model version and original limit. A forecast can cross under recent pace alone. An owner can check whether there was a local notice on a projected-risk revision. An estimate on Watch may have produced none. An escalation or a correction can also create a notice. Delivery, reading and action are unknown.

At close, read the first accepted total and the latest corrected total side by side with each forecast. If previously recorded days changed, the signed difference splits into two parts.

- Revisions through the original cutoff change the amount that was already recorded.
- Later days contribute their recorded spending less the remaining amount forecast at issue.

For example, an outlook of $360 included $84 recorded in the first week. The corrected first week becomes $331. The later days cost $115 against $276 forecast. The difference is +$247 from corrections and −$161 from later days. The close is $446. A newly backdated overrun can precede the original notice.

## What counts

The current cycle starts after the latest archive. The monitor reads immutable budget events through the reviewed revision, including events outside the 30-change display. It selects the first and most recent eligible cycle-end forecasts. Each requires a recorded outlook while still within budget and before the first complete close. Notes and acknowledgements never count. The issue date is when the monitor calculated a material result. No forecast is reconstructed from a later file. **Check the forecast** remains a separate next-day replay using the current, possibly corrected, series.

Compare both the selected outlook and recent pace to the recorded close using exact amounts before display rounding. An overrun means strictly above the limit. Use the limit in force at each forecast. A later limit change can make a comparison disagree with the current budget headline. Only the owner's view and owner-generated brief show timing of the first local notice with a projected overrun. Measure UTC date distance to the first recorded crossing of that notice's limit. Same-day order is unknown. Threshold-only and operational alerts are outside this measure.

The latest correction points to the importing revision even after later notes. Archived cycles remain subject to the existing retention and workspace deletion rules. Download the revision-bound brief before archiving to keep the comparison. A downloaded copy is outside workspace deletion.

## Independent synthetic check

Run `.venv/bin/python -m enterprise test enterprise.test_issued enterprise.test_monitor` in the local PostgreSQL test environment. An independent AI prepared the six paired statements in [the test panel](../../yawn/enterprise/test_issued.py) before implementation. All use a $300 limit and a day-eight forecast. No customer or provider data was used.

| Case | Outlook | First close | Revised close | Absolute error, first → latest |
|---|---:|---:|---:|---:|
| Late charge | 360 | 291 | 307 | 69 → 53 |
| Correction to limit | 360 | 314 | 300 | 46 → 60 |
| One over | 240 | 300 | 301 | 60 → 61 |
| Duplicate removed | 240 | 313 | 298 | 73 → 58 |
| Reallocation | 360 | 360 | 360 | 0 → 0 |
| Unchanged | 240 | 240 | 240 | 0 → 0 |

The same three cycles had a local projected-risk notice throughout. Two preceded overruns and one closed within budget under each set of statements. One overrun lacked a projection notice in each set. Four of six budget classifications changed correctness even though aggregate counts stayed identical. Mean absolute error moved from $41.33 to $38.67 with the forecasts frozen. These deliberately selected cases test accounting and timing. They cannot estimate real-world accuracy, false alarm rates or savings.
