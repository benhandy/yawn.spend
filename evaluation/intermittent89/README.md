# Can earlier warnings survive interruptions?

**The combined target was missed.** On disjoint confirmation histories the refined rule gained 17 early warnings without corrections and two with corrections. No previously early warning was lost. Repeat projection notices fell in both arms. Neither arm exceeded 80% coverage.

An independent AI prepared 400 fictional USD histories across ten spending patterns, each with three interruptions and a paired version with provisional charges. The confirmation cohort uses the same generator with 400 new histories and an independently selected seed. Each arm contains 200 eventual overruns and 200 cycles within budget. The two cohorts and the two arms are not pooled. [Frozen definitions and confirmation plan](PROTOCOL.md).

## First panel and separate confirmation

Early means the first local notice on a projected-risk revision preceded the final strict budget crossing by at least three UTC calendar dates. Same-day order is unknown. Repeats include required escalations and corrections after the first projection notice. The baseline is [de067da](https://github.com/benhandy/yawn.spend/commit/de067daee01fe9063639797172a86359900bac3f).

| Cohort and policy | Early / 200 | Repeats | Flagged within budget / 200 | All notices |
|---|---:|---:|---:|---:|
| First · baseline | 146 | 246 | 97 | 3,487 |
| First · blind candidate | 162 | 248 | 106 | 3,529 |
| First · refined retest | 162 | 246 | 106 | 3,527 |
| First with corrections · baseline | 160 | 577 | 117 | 5,018 |
| First with corrections · blind candidate | 165 | 580 | 121 | 5,040 |
| First with corrections · refined retest | 165 | 578 | 121 | 5,038 |
| Confirmation · baseline | 139 | 288 | 109 | 3,511 |
| Confirmation · refined | 156 | 250 | 116 | 3,505 |
| Confirmation with corrections · baseline | 156 | 639 | 126 | 5,053 |
| Confirmation with corrections · refined | 158 | 628 | 129 | 5,051 |

The original blind candidate met the coverage goal but issued more repeats. After the development comparison, requiring both estimates to cross within a week removed two repeats per arm in the first cohort. That retest was no longer blind. The separate confirmation retained the full denominator. Strictly exceeding 80% needed 161 early warnings, five and three more than observed. Flagged cycles within budget increased by seven and three. An investigation can still be legitimate. No real receipt, intervention, workload or avoided spending was measured.

Of the 158 early warnings with corrections in confirmation, 107 were still early when excluding correction-triggered notices. This calculation holds the actual escalation history fixed. Timing depends on immediate confirmation of amendments. Threshold-only alerts do not earn forecast credit.

## Limits of a more aggressive rule

A diagnostic issues a notice on the very first projected risk, preserving later escalations. It cannot create evidence during a hold. On confirmation, coverage would reach 167 and 166, but repeats would rise to 302 and 744, with 138 and 143 within-budget investigations. This diagnostic is outside production. In the corrected group, 34 overruns had no eligible projection three dates ahead. These include 13 incident and eight prepaid cases. Scheduled commitments or earlier evidence would be more informative than additional reminders in such cases.

## Reproduce from the repository root

Run with normal Python assertions enabled.

```sh
python3 -m unittest enterprise.test_interrupted enterprise.test_watch_priority enterprise.test_intervention
python3 -m evaluation.reliability88.verify
python3 -m evaluation.intermittent89.verify
python3 -m evaluation.intermittent89.ceiling
```

The original [1,920 outcomes](../reliability88/expected.json) use the byte-identical released transition in baseline.py. The second verifier also runs the live policy on those histories and compares the full outcome digest. [first.json](first.json) records the initial candidate at 613ab7f. [expected.json](expected.json) records the new policy on both cohorts. To inspect individual paired notices, call `evaluation.intermittent89.compare.run(confirmation=True)` and use its second return value. Day zero is 14 February 2028 UTC. No future statement is available to the transition function.
