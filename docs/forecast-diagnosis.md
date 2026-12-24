# Forecast diagnosis before v1

Run `python3 -m enterprise.test_watch_math` and `python3 -m enterprise.forecast_replay` from the repository root. The original test file SHA-256 is dfa49509fe073887259f645503bd0950594e517a541fdd3b891c494dd5d789d8. The replay freezes the file including integer oracle and paths, then fingerprints ordered observations including outcomes. Original panel hash 51aff59e5a1c77bd6aa2499bef13b8fccf67e620ecdd9e840c07a1a8bf9c5ad3. See [original evaluation](monitor-evaluation.md).

Reproduced before changing the engine. Of 36 complete prefixes, two had already breached. On the 34 warning opportunities (19 eventual overruns) recent pace gave 9 hits, 10 misses, 3 false alarms, 9.7 days' mean lead on hits and $43,638 mean absolute error. Cycle average gave 6 hits, 13 misses, 3 false alarms, 10.3 days and $45,197. All dates are UTC. First day of intervention is the day after the cutoff.

| Recent error and day observed | Actual close vs budget | Days remaining before breach at missed checks | What the prefix supports |
|---|---:|---|---|
| Ramp missed 7, 14 | +$11,250 | 21, 14 | Persistent equal daily increases. Test linear continuation. |
| Compounding missed 7, 14, 21 | +$10,105 | 22, 15, 8 | Repeatedly increasing increments. Test bounded growth continuation with flat alternatives. |
| Launch missed 7 | +$32,700 | 19 | No pre-launch signal. Day 14 warning leaves 12 days. |
| Monthly peak missed 7, 14, 21 | +$19,200 | 21, 14, 7 | No prior peak or calendar. A verified schedule might help. |
| Temporary pause missed 14 | +$17,500 | 13 | Restart unknown. Show resumption risk, preserve the recorded zeros. |
| Spike false alarm 14 | −$13,300 | — | One day near baseline after a burst. Show normalisation and continuation. |
| Shutdown false alarms 7, 14 | −$39,400 | — | Two rational warnings on stable high use before an unannounced shutdown. |

Missed exposure was $160,615 summed over observations, or $90,755 counting each affected cycle once. The two cycles with no timely warning at any sampled cutoff closed $29,305 over in aggregate. Three false alarms could prompt three investigations on two cycles. At an illustrative 30 minutes each that is 90 minutes of review. Real intervention costs and avoidable spend are unknown. No stale or incomplete evidence in this panel. No method can infer unobserved decisions reliably from identical prefixes.

## Development protocol

Frozen development observation hash f6c2f9a16d0903ca362fd1f5d60207a0789ce1c5f7d3bfba79adb3d7d6ee3454. The generator uses seed 7511 for 160 synthetic cycles across eight mechanisms with checks every fourth day. All 976 pre-breach observations count, including exact budget use. Strictly greater than budget is over. Every eligible prefix must yield a point estimate. Compare primary outlook with exact recent and cycle pace using identical prefixes, without counting adverse alternatives as hits. Aim to reduce mean absolute error and misses without increasing false positives, retain mean lead within one day and preserve the original arithmetic oracle. Recent baseline had 299 hits, 90 misses, 64 false positives and $21,069 MAE. Cycle average had 285 hits, 104 misses, 61 false positives and $22,882 MAE. Results are correlated, visible to developers and specific to these fixtures. Independent evaluation is separate.

## Conditional outlook v1

The outlook uses the same validated prefix as the original pace calculation. No fit on other businesses, no future calendar, no provider assumptions, no fitted probabilities. For each prefix with at least three complete days and an open fresh cycle, select the first supported daily path.

1. Compare the last two seven-day blocks. If the absolute weekday differences sum to at most a quarter of the last week's absolute variation around its mean, and variation is nonzero, repeat their weekday averages.
2. With seven days, continue a positive daily increment with a constant, strictly positive second difference. Otherwise fit a robust trend over the most recent 7–14 days. Use the median of every pairwise slope and the median implied final level. Require a nonnegative level, fitted movement at least six times the mean absolute residual, and no residual above half the movement. Stop declines at zero. Both methods hold the daily amount flat after 28 projected days.
3. With at least seven days, if the last three days are all outside the preceding 4–7 day range on one side, and their spread is at most a fifth of their average, extend that three-day average.
4. If a day exceeded twice the positive 7–14 day median but at least four days this week including the latest are within 20% of that median, assume the median resumes.
5. Otherwise retain recent pace, identifying short histories and steady weeks. These cutoffs are engineering assumptions. A clean mechanical pattern can still end tomorrow.

Sum unrounded fractions from the recorded balance. The first day strictly above the allowance determines crossing. Exact equality exhausts the allowance. Residuals and every decision use fractions. Only display strings round. No statistical interval. The range spans distinct paths including recent, cycle, earlier pace and ±10% of the recent pace. Dates span only paths that cross. Earlier pace excludes the latest three days after at least ten observations. When lag is tolerated the projection also covers unobserved days since the evidence cutoff. Do not set a daily target until current. Hold forecasts for stale data, pauses, short prefixes and closed cycles. The primary and original recent warnings each trigger review. An alternative alone does not. A new 10%-of-budget risk band on either, first exhaustion, or first projected crossing within three days can reopen an acknowledged review. Remember high marks within a status to avoid repeated escalations. Historical events retain their original interpretation.

## Replays after freeze at 30874ff

| Panel and decision | Hits | Misses | False alarms | Precision | Recall | MAE | Mean lead |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original primary | 14 | 5 | 2 | 87.5% | 73.7% | $33,253 | 11.9 days |
| Original either warning | 14 | 5 | 3 | 82.4% | 73.7% | — | 11.9 days |
| Development primary | 301 | 88 | 50 | 85.8% | 77.4% | $18,265 | 8.9 days |
| Development either warning | 318 | 71 | 64 | 83.2% | 81.7% | — | 9.3 days |

Development MAE by remaining days, rounded USD.

| Days | Checks | Recent | Cycle | Primary |
|---|---:|---:|---:|---:|
| 1–7 | 188 | 3,718 | 6,664 | 2,246 |
| 8–14 | 252 | 14,763 | 18,179 | 10,224 |
| 15+ | 536 | 30,120 | 30,782 | 27,665 |

The most useful signal was visible growth. Both clean original growth paths were caught at all cutoffs. The false spike prediction disappeared from the primary estimate but remained a recent-pace warning. Original primary missed exposure fell to $107,800 observation-weighted. Mean signed error moved from −$644 to +$5,788. Development primary missed exposure fell to $2,192,437 observation-weighted, with bias −$3,378. MAE improved on noisy ramps, decline, batches, launches and stops. It worsened on steady ($2,017 to $2,162), highly variable ($15,608 to $17,763) and weekly ($10,984 to $22,119) paths. A burst may look isolated before the second week. Retain both pace checks and seek verified recurrence information. No general accuracy claim or permission to automate spending decisions follows from these fixtures.
