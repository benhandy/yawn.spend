# Intake evaluation 110

An independent AI evaluator wrote these fictional CSV cases against the stated intake contract and baseline 78ad930. No application imports, live exports or participant data. The source and handwritten answers are fixed together. Verify with `shasum -a 256 -c SHA256SUMS` in this directory.

Run `cases("main")` first. Reserve `cases("holdout")` until the candidate is frozen after main review. Keep first scores, candidate commits and subsequent replays separate. The two splits use different source bytes and share some failure families. They measure contract coverage, not the frequency of formats or human success.

| Split | Daily eligible | Daily held | Bill eligible | Bill held |
| --- | ---: | ---: | ---: | ---: |
| Main | 37 | 44 | 2 | 7 |
| Holdout | 13 | 47 | 2 | 7 |

For each daily case pass the raw bytes as a .csv upload and the supplied policy to snapshot. Require exactly the expected ordered date and normalized decimal strings. For bills call parse with the raw bytes and extension csv. Require the full expected dictionary including source row numbers, currency, subcent precision and optional control. None requires a validation rejection (ValueError). Exceptions outside the validation contract are failures. Report exact eligible, correct holds, incorrect accepts, wrong outputs and crashes separately. Require all cases correct, with zero false accepts.

Daily files declare one scope and one unit. Recognize only unambiguous headings including case and space/underscore variants. Keep values exact. A full day in this test is one ISO date row, starting on the policy start and continuing without gaps. A prefix is valid. No inference from invoice dates, projections, native detail, tokens or totals. The original four-column provider bill is a distinct route. Its two accepted variants differ in whether the exact printed total is present. Neither proves authenticity.
