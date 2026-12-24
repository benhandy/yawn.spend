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
