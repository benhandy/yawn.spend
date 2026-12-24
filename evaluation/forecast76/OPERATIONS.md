# Post-hoc operational analysis

This secondary analysis reuses both previously scored synthetic panels at
commit `30874ff`. No tuning or new blind test was performed. Run
`PYTHONPATH="$ROOT" python3 "$PANEL/operations.py" > OPERATIONS.md` from the
scratch directory described in [the protocol](PROTOCOL.md), using the frozen
checkout as ROOT.

A day is eligible after three closed days, with time remaining and no prior
strict overrun. The positive outcome is a final total above the limit. Either
forecast means the recent or outlook risk flag is true. The 90% signal is an
observed usage fact. Its precision and recall below describe its usefulness
as a warning of later overrun. The last row counts any of these signals.
These are evaluation states, independent of notification delivery or deduplication.
A cycle alerts if any eligible day alerts. Lead is the median number of days
from first signal to actual overrun among detected cycles. Zero means today.

The envelope spans the lowest through highest exact scenario close, inclusive.
It has no assigned probability. Dollar bias is forecast minus final total,
averaged across days. A union of flags has no single dollar estimate.

Actual checks use every closed prefix, including the first two days and cycle
close. Integer-cent running totals independently establish the first date above
limit, exhaustion at or above limit, the 90% flag and over or closed status.
Projected future dates do not count as actual crossings. Forecast checks compare
both flags with strict exact-total comparisons and the union with projected status.


## Validation

11,547 eligible days. 480 cycles. 4,536 closes inside the scenario envelope (39.28% of daily projections).

| Signal | Day TP / FP / FN / TN | Day precision | Day recall | Cycle TP / FP / FN / TN | Cycle precision | Cycle recall | Lead days |
|---|---|---:|---:|---|---:|---:|---:|
| Recent | 4069 / 900 / 956 / 5622 | 81.89% | 80.98% | 237 / 88 / 5 / 150 | 72.92% | 97.93% | 18 |
| Outlook | 4038 / 853 / 987 / 5669 | 82.56% | 80.36% | 238 / 100 / 4 / 138 | 70.41% | 98.35% | 18.0 |
| Either forecast | 4091 / 934 / 934 / 5588 | 81.41% | 81.41% | 238 / 100 / 4 / 138 | 70.41% | 98.35% | 18.0 |
| 90% reached | 536 / 96 / 4489 / 6426 | 84.81% | 10.67% | 230 / 41 / 12 / 197 | 84.87% | 95.04% | 1.0 |
| Either or 90% | 4099 / 996 / 926 / 5526 | 80.45% | 81.57% | 238 / 105 / 4 / 133 | 69.39% | 98.35% | 18.0 |

| Projection | MAE in USD | Bias in USD |
|---|---:|---:|
| Recent | 1,413.44 | -129.70 |
| Outlook | 1,453.12 | -124.38 |
| Since start | 1,479.21 | -133.55 |

0 discrepancies across 14,600 actual snapshots, including 1,855 over limit, 1 exactly at limit and 0 exactly at 90%. 0 forecast flag discrepancies on eligible days.

## Holdout

11,614 eligible days. 480 cycles. 4,476 closes inside the scenario envelope (38.54% of daily projections).

| Signal | Day TP / FP / FN / TN | Day precision | Day recall | Cycle TP / FP / FN / TN | Cycle precision | Cycle recall | Lead days |
|---|---|---:|---:|---|---:|---:|---:|
| Recent | 4014 / 886 / 1080 / 5634 | 81.92% | 78.80% | 241 / 104 / 2 / 133 | 69.86% | 99.18% | 18 |
| Outlook | 4000 / 812 / 1094 / 5708 | 83.13% | 78.52% | 241 / 113 / 2 / 124 | 68.08% | 99.18% | 18 |
| Either forecast | 4060 / 916 / 1034 / 5604 | 81.59% | 79.70% | 241 / 113 / 2 / 124 | 68.08% | 99.18% | 18 |
| 90% reached | 535 / 97 / 4559 / 6423 | 84.65% | 10.50% | 232 / 45 / 11 / 192 | 83.75% | 95.47% | 1.0 |
| Either or 90% | 4067 / 985 / 1027 / 5535 | 80.50% | 79.84% | 243 / 115 / 0 / 122 | 67.88% | 100.00% | 18 |

| Projection | MAE in USD | Bias in USD |
|---|---:|---:|
| Recent | 1,702.67 | -387.14 |
| Outlook | 1,663.35 | -331.43 |
| Since start | 1,778.07 | -429.08 |

0 discrepancies across 14,620 actual snapshots, including 1,809 over limit, 0 exactly at limit and 0 exactly at 90%. 0 forecast flag discrepancies on eligible days.

## Pooled

23,161 eligible days. 960 cycles. 9,012 closes inside the scenario envelope (38.91% of daily projections).

| Signal | Day TP / FP / FN / TN | Day precision | Day recall | Cycle TP / FP / FN / TN | Cycle precision | Cycle recall | Lead days |
|---|---|---:|---:|---|---:|---:|---:|
| Recent | 8083 / 1786 / 2036 / 11256 | 81.90% | 79.88% | 478 / 192 / 7 / 283 | 71.34% | 98.56% | 18.0 |
| Outlook | 8038 / 1665 / 2081 / 11377 | 82.84% | 79.43% | 479 / 213 / 6 / 262 | 69.22% | 98.76% | 18 |
| Either forecast | 8151 / 1850 / 1968 / 11192 | 81.50% | 80.55% | 479 / 213 / 6 / 262 | 69.22% | 98.76% | 18 |
| 90% reached | 1071 / 193 / 9048 / 12849 | 84.73% | 10.58% | 462 / 86 / 23 / 389 | 84.31% | 95.26% | 1.0 |
| Either or 90% | 8166 / 1981 / 1953 / 11061 | 80.48% | 80.70% | 481 / 220 / 4 / 255 | 68.62% | 99.18% | 18 |

| Projection | MAE in USD | Bias in USD |
|---|---:|---:|
| Recent | 1,558.47 | -258.80 |
| Outlook | 1,558.54 | -228.20 |
| Since start | 1,629.07 | -281.74 |

0 discrepancies across 29,220 actual snapshots, including 3,664 over limit, 1 exactly at limit and 0 exactly at 90%. 0 forecast flag discrepancies on eligible days.

## Separate boundary controls

0 actual discrepancies in 15 snapshots, including 6 at exactly USD 10 and 2 at exactly USD 9. The cases cover equality followed by no charge, a one-cent overrun, an early crossing and a cycle closing exactly at the cap.
