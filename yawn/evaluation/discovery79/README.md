# How much time was left?

Synthetic study only. [Protocol](PROTOCOL.md) and [hashes](SHA256SUMS)
committed at 41205da before any scores. Independent evaluation of frozen
bce05b7 against dffa5fd. Compare [validation](validation.json) and
[holdout](holdout.json) within splits. Do not use these published cases
as a blind sample again.

## Reproduction

From `yawn/` with the enterprise Python 3.13 environment and both
commits available, run the following. No database or provider connection is
used. Choose a new scratch directory to preserve generated ledgers, labels,
archived source trees and per-cycle results.

```sh
scratch=$(mktemp -d)/run
GIT_DIR=$(git rev-parse --absolute-git-dir) sh evaluation/discovery79/replay.sh "$scratch"
(cd "$scratch" && "$OLDPWD/.venv/bin/python" "$OLDPWD/evaluation/discovery79/verify_results.py")
```

The replay checks sealed inputs, regenerates both reports and compares bytes.
The separate post-run check reconciles exposure and useful counts in all 209
policy/window cells per split, hard-limit outcomes and twin decisions.
In the raw files, first times are UTC minutes from period start. Compare those
to stop (breach or close). A missing timestamp means no such signal during
observation. In JSON, omitted counter buckets equal zero. No ratios are
defined for empty denominators. The summary uses groups.all.response for
personalized delays and windows for fixed response hours. Counts compare
candidate against the named reference. Money fields use USD cents. Each
*_min pair gives lower decile then median in minutes. Lead describes detected
overruns only. The grids reuse one configured candidate per account.

## Decision

Keep the escalation experimental. Validation had 174 overruns in 384 cycles.
Useful actions rose from 81 to 85, false investigations from 56 to 58.
The untouched 1,920-cycle test contained 865 overruns. Configured response
time plus delivery produced the following results.

| Signal | Advance hits | Useful | False cycles | Median raw days |
|---|---:|---:|---:|---:|
| Previous action | 599 | 435 | 279 | 8.28 |
| Candidate action | 600 | 461 | 286 | 9.09 |
| Visible risk | 609 | 520 | 357 | 15.11 |
| Same rows, configured actual | 505 | 223 | 210 | 1.53 |
| Earlier knowledge, configured actual | 688 | 348 | 376 | 2.09 |
| Earlier knowledge, 50% | 848 | 676 | 961 | 9.44 |
| Same rows, simple pace | 662 | 533 | 251 | 15.06 |

Candidate gained one hit, lost none and produced 26 additional useful
signals against baseline. It improved timing on USD 1,493,143.74 of final
excess. USD 8,766,260.76 had sufficient notice, USD 2,996,455.52 too little
and USD 5,932,371.17 none, down only USD 4,983.18 missed. Median slack
was 4.55 days, lower decile −3.55 days. None of this is avoided spend.

Against privileged configured alerts, 189 overruns had useful candidate
notice alone, 76 reference alone and 328 neither. Adding candidate to that
control introduces 83 extra false investigations. Simple pace beat the
candidate with fewer false cycles, including 113 useful overruns candidate
missed versus 41 the other way. This warrants a fresh prospective comparison
of a transparent pace rule including notice burden before rollout.

| Required hours after receipt | Previous | Candidate | Equal configured | Earlier configured | Simple pace |
|---:|---:|---:|---:|---:|---:|
| 0 | 595 | 596 | 483 | 685 | 658 |
| 1 | 594 | 595 | 478 | 683 | 656 |
| 6 | 581 | 583 | 435 | 670 | 646 |
| 12 | 574 | 576 | 394 | 637 | 635 |
| 24 | 556 | 560 | 321 | 535 | 616 |
| 48 | 532 | 538 | 200 | 355 | 589 |
| 72 | 500 | 515 | 126 | 232 | 561 |
| 120 | 405 | 442 | 35 | 66 | 502 |
| 168 | 342 | 373 | 13 | 11 | 459 |
| 240 | 239 | 263 | 5 | 2 | 398 |
| 336 | 87 | 97 | 0 | 0 | 350 |

All 295 observable material overruns had advance action, but only 503 of
744 material overall. No advance actions occurred on 108 late-feed
overruns, 40 missing-feed overruns or 80 twin shocks (strata can overlap).
Privileged configured alerts retained 48 useful hits on late feeds.
Perfect clipping left zero overruns yet triggered 66 candidate investigations
in 80 cycles. Keep native safeguards. Confirm control coverage before
estimating any incremental prevention value.

Daily precision slipped from 71.24% to 71.08%, false positive rate rose
from 6.06% to 6.49%, repeat notices from 1,069 to 1,130. Forecast error
was unchanged (USD 12,627.76 MAE, −6,323.57 bias, 2,625.20 adjacent
movement across variable account sizes). There were 17,661 forecast
abstentions in 51,243 days. Recall, precision, lead, repeat burden and
missed exposure goals failed. Observable recall and daily false positive
rate passed. Across 59,691 snapshots including 5,408 breached and 8,848
threshold observations, no checked financial or freshness discrepancies,
suppressed fresh breaches or unchanged duplicate actions appeared.
This tests pure decisions under simulated ingestion, not a live alert service.
