# Fewer interruptions cost useful warnings

**Reject the selected challenger for promotion.** On the single fresh holdout,
pace_guard caught 685 of 1,090 overruns in time. Every one was also caught by
the adaptive spreadsheet. The spreadsheet alone caught 73 others. Both missed
332 response deadlines. The challenger avoided 146 false investigations with
no new ones. This amounts to two avoided investigations for each lost timely
warning. Their relative commercial value remains unknown.

[Protocol](PROTOCOL.md) and [SHA-256 seals](SHA256SUMS) were committed at
be0c4b8, [validation selection](SELECTION.md) at bd09175 and [holdout
results](holdout.json) at a359995. All three challengers appear in
[validation](validation.json). Only the winner ran against holdout. Both
other approaches remain experimental. These fictional businesses and their
operational assumptions cannot establish demand, achievable savings or
real-world alert delivery.

## Holdout decision

All 2,304 cycles count, including 1,214 without a breach. Each cell is a
cycle count. Useful means there was time to complete a response before
crossing. Late means the signal preceded crossing but left insufficient time.
A false investigation includes any pre-close warning on a negative cycle,
even when the configured threshold objectively warranted review.

| Method | Useful | Late | No advance | False |
| --- | ---: | ---: | ---: | ---: |
| Selected pace_guard | 685 | 149 | 256 | 459 |
| Selected adaptive blend | 758 | 110 | 222 | 605 |
| Matched cumulative pace | 739 | 122 | 229 | 585 |
| Original unrestricted rule on this new panel | 842 | 126 | 122 | 496 |
| Frozen production | 691 | 139 | 260 | 548 |
| Three-day average | 805 | 76 | 209 | 713 |
| Seven-day average | 773 | 95 | 222 | 634 |
| Fourteen-day average | 755 | 111 | 224 | 593 |
| Weekday spreadsheet | 769 | 97 | 224 | 622 |
| Spreadsheet with extra historical export | 768 | 100 | 222 | 613 |
| Configured threshold, matched data | 309 | 298 | 483 | 303 |
| Configured threshold, privileged feed | 438 | 371 | 281 | 474 |

The primary relative change was −9.63% (paired whole-business bootstrap
95% interval −12.36% to −7.07%). Absolute changes were −73 useful cycles
(−94 to −53) and −146 false cycles (−179 to −114). Joint timely signals
had median lead gain zero and lower decile −6 days. Agent and launch
workloads contributed 30 of the 73 losses. Temporary blips and steady
workloads accounted for 47 of the 146 avoided investigations. Against
production the challenger gained 77 timely warnings and lost 83, a net
−6 (−40 to +26). A claim of improved useful detection fails.

| Prespecified gate | Result |
| --- | --- |
| ≥10% improvement and positive lower bound | Failed |
| No additional false cycles | Passed |
| ≥95% observable material | 353/354 passed. All material 537/842 |
| Median joint lead gain ≥24 hours | Failed |
| ≥15% less missed flexible exposure | Failed. USD 1,631,941.31 vs 1,369,735.98 |
| ≥25% fewer negative repeats than production | Failed. 319 vs 379, down 15.8% |
| ≥5% less matched MAE | Failed. USD 21,844.13 vs 20,003.56 |

Identified excess with enough time fell by USD 1,416,477.71 against the
blend. The challenger identified USD 14,839,288.12 in time, USD 2,760,578.77
late and USD 5,948,098.69 without advance warning. Flexible exposure is an
independent hypothetical subset, assuming immediate stoppability after
response. Identified amounts are neither savings nor promises of control.

## Where the decision changes

* With current evidence, cumulative pace alone gave 720 useful and 446
  false cycles. Adding the common observed threshold yielded 739 and 585.
  Allowing stale snapshots for pace alone raised counts to 842 and 496.
  An unrestricted spreadsheet is a different evidence policy.
* Prompt delivery of daily exports restored the challenger to 832 useful
  and 533 false. The same assumption gave matched pace 882 and 661.
  No matched policy could issue a fresh advance warning on the 149 breaches
  with constant reporting lag. Resolving gaps matters even with unchanged
  forecasts. This counterfactual assumes the missing evidence can be supplied.
* Using only the challenger's point estimate plus observed control gave
  705 useful and 469 false. Its review policy traded away 20 timely signals
  to avoid ten false cycles. The frozen production visible signal gave 793
  and 730, compared with its prioritised 691 and 548.
* Starting conditional pace on day one gave 751 useful and 602 false, versus
  day three 739 and 585, day seven 691 and 456, and halfway 578 and 393.
  These sensitivities do not authorise changing the evidence minimum.
* A diligent daily blend scored 758 and 605. Weekday office review gave 721
  and 552, three scheduled checks a week 710 and 529. Adding the challenger
  to a privileged threshold alone gave 334 extra timely warnings and 126
  extra false cycles. Adding it to that threshold plus weekday blend gave
  13 and six. It added zero to either the daily blend or the full stack.
* Matched observed 50% alerts gave 720 and 986, compared with 177 and 101
  at 95%. Threshold choice can dominate model choice. Response time also
  matters. At immediate response the challenger had 833 timely versus 868
  for the blend, at 72 hours 717 versus 801, at 14 days 403 versus 517.

## Accuracy and audit

All matched methods supplied 46,787 forecasts across 63,315 pre-event
decisions. There were 12,584 decisions without current evidence. Challenger
WAPE was 26.64% versus 24.40% for the blend. It underpredicted 75.28% of
the time. Mean adjacent movement improved to USD 2,498.73 from 3,170.41.
The additional-history worksheet had lowest descriptive MAE at USD 19,373.23.
The three-day average led matched simple methods on useful count with 713
false cycles. Neither changes the validation-selected comparator. Production's
conditional envelope covered 34.59% of eligible closes with mean width
USD 13,334.72. A probability guarantee would be misleading.

All assertions passed on 71,113 snapshots, including 3,587 fresh open
breaches and 72 indistinguishable prefix pairs. The harness coalesced 2,304
duplicate observations at input. Replay checks arithmetic, coverage and
decision routing. It cannot establish persistent idempotence, access control,
product quality or customer economics. Operational variants and reference
thresholds record first signal only. Their repeat and daily counters are
unmeasured even where stored as zero. Sparse pairing counters omit zeroes.
Amounts in JSON are cents, delays minutes, quantile pairs p10 and median.
The discordant map contains pre-event first signal times for overrun cycles
where useful outcomes differed. Reconstruct event and delay from the
generated ledger and labels.

## Reproduce from the repository root

Run `python3 evaluation/forecast80/verify.py` for a fast checksum, fixture
regeneration and accounting check. Run `sh evaluation/forecast80/replay.sh`
to reproduce both published files byte for byte using full Git history,
Python 3.13.2, tar and shasum. The replay extracts frozen source into a
temporary directory. The study used no customer data, network services or
provider access. Any future model selection requires a new independent panel.
