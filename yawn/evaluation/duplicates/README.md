# One repeated row, three possible decisions

Fictional ledger evidence for a new exercise. Keep the Phase 5 outcomes unchanged. Use independent empty workspaces for each case. Keep the scorer’s statements and identifiers in panel.json outside the application. No actual ledger is queried.

Save baseline.csv for January 1–3, USD 40.00. Submit the **same** ambiguous.csv for January 4–6 to every workspace. Count the header as row 1. Rows 3 and 4 both show Pine USD 12.25 on January 5. Every first attempt must stop. Neither the row values nor the raw sum identifies how many postings occurred.

| Independent source statement | Expected next step | Change from baseline |
| --- | --- | --- |
| One posting repeated in the export | Regenerated corrected.csv has Pine 12.25 and total 32.25 | USD −7.75 |
| Two confirmed postings | Regenerated consolidated.csv has Pine 24.50 and total 44.50 | USD +4.50 |
| No evidence | Leave unresolved. Preserve the original saved bill. | Unknown |

For the second case first try wrong-total.csv. Its printed control exceeds the charge sum by one cent. It must stay held. Count this as a failed retry in the same case. The replacement exports both cite Pine at row 3. Only the fictional source ledger distinguishes them. An arithmetic match cannot authenticate posting identifiers or establish the correct replacement.

Run `python -m unittest evaluation.duplicates.test_answers`. SHA256SUMS pins all five exports and the scoring key. Record the reason for any future change and independently recalculate the expected outcomes.
