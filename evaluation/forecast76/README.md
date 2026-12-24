# Frozen forecast evaluation

The candidate improved daily precision in both synthetic splits. It also
missed more overrun days than the seven-day control in both splits. In the
holdout, each detected 241 of 243 overrun cycles at least once. Of the 237
other cycles, the candidate raised at least one false alert in 113, compared
with 104 for seven days and 87 for the since-start control. Daily precision
alone therefore understates the interruption cost. The candidate also changed
warning state more often. No method dominates across these measures.

The evaluator sealed both panels and the [protocol](PROTOCOL.md) before scoring.
Validation and holdout ran once each in sequence without tuning. Candidate
commit `30874fff1ae39ca1332ecca06ccf45df532dc452` had matching source hashes
before and after scoring. The generated JSON files include every family and
horizon. No cycle was excluded. Combined rows pool counts and weight mean
errors by observations using the stored split summaries. The lead column
gives the median in each split separately. All numbers describe fictional USD
billing cycles. Missed excess is a descriptive sum, not avoidable spend.

| Split | Method | Prefixes | Recall | Precision | FPR | MAE / cap | Flips | Missed cycles | False alert cycles | Missed excess USD | Lead days |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| validation | candidate | 11547 | 80.36% | 82.56% | 13.08% | 16.00% | 4.66% | 4 | 100 | 1444.95 | 18 |
| validation | last_seven | 11547 | 80.98% | 81.89% | 13.80% | 16.00% | 3.76% | 5 | 88 | 1445.00 | 18 |
| validation | since_start | 11547 | 80.70% | 80.50% | 15.06% | 16.54% | 3.14% | 5 | 79 | 1445.00 | 18 |
| holdout | candidate | 11614 | 78.52% | 83.13% | 12.45% | 16.36% | 5.16% | 2 | 113 | 777.72 | 18 |
| holdout | last_seven | 11614 | 78.80% | 81.92% | 13.59% | 16.74% | 4.20% | 2 | 104 | 777.72 | 18 |
| holdout | since_start | 11614 | 77.56% | 82.06% | 13.25% | 17.35% | 3.21% | 4 | 87 | 13888.35 | 18 |
| combined | candidate | 23161 | 79.43% | 82.84% | 12.77% | 16.18% | 4.91% | 6 | 213 | 2222.67 | 18 / 18 |
| combined | last_seven | 23161 | 79.88% | 81.90% | 13.69% | 16.37% | 3.98% | 7 | 192 | 2222.72 | 18 / 18 |
| combined | since_start | 23161 | 79.12% | 81.26% | 14.15% | 16.95% | 3.17% | 9 | 166 | 15333.35 | 18 / 18 |

To check a reproduction, copy this directory to scratch space, set PANEL to
the copy and use the frozen checkout as ROOT. Follow the protocol in that
scratch directory, then run `shasum -a 256 -c SHA256SUMS` and
`shasum -a 256 -c RESULTS.sha256`. Check candidate sources with
`shasum -a 256 -c "$PANEL/CANDIDATE.sha256"` from ROOT.
