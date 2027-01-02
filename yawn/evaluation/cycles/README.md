# Two billing cycles · Synthetic answer key

These are scripted exercises. No participant returned, received assistance or made a purchasing decision. Use fictional identities only. Keep this key away from anyone taking a future uncoached test.

The hand-calculated controls were fixed before running the financial engine. Each source covers a complete calendar month. On day 12 the leading provider supplies one charge on row 13. The second provider accounts for every other day. In integer cents, multiply the daily charge by the number of remaining days and add the day-12 charge. For example, Elm moves from 30 × 1,000 + 15,025 to 30 × 950 + 22,075. Attribution stops at the recorded provider and date. Usage, payment, causation and savings remain unconfirmed.

| Business | Currency | First → second | Day-12 change | Other change | Script |
|---|---|---|---|---|---|
| Elm Studio | USD | 450.25 → 505.75 | +70.50 | −15.00 | Clean pair |
| Lake Press | EUR | 470.00 → 410.00 | −75.00 | +15.00 | No printed first total. Second total off by one cent. Retry unaided with the clean source. |
| Reed Works | GBP | 406.89 → 426.90 | +23.01 | −3.00 | Day 17 missing. Script a reminder to regenerate the complete export before retrying. |
| Opal Office | USD | 240.00 → 227.50 | −20.00 | +7.50 | Repeated day-12 posting. Withhold the clean second export in the journey. |
| Vale Design | EUR | 478.00 → 510.00 | — | — | Both files valid. Thirty and 31 days cannot be compared. |

Use the second-cycle hold file first where supplied. The clean file for Opal establishes independent eligibility but stays out of the simulated user flow. Keep all four eligible businesses in the comparison denominator. Distinguish first-attempt success from self-recovery and assisted recovery. Keep all three correctable holds in the recovery denominator. Exclude Vale only from equal-duration comparisons. Never sum amounts across businesses.

Run `python -m unittest evaluation.cycles.test_answers` from the repository root. SHA256SUMS covers the manifest and all exports. A future revision requires a separately calculated answer and a recorded reason.
