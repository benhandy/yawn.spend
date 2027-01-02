# Reading a spend review

Run the commands in this guide from `yawn/`.

Open **Sample review** on the public site to try Aster Studio. Choose a comparison and follow a provider to its rows. The initial USD 64,000 increase is the sum of South +78,000, North −9,000 and Harbor −5,000. Matched Tuesdays account for USD 18,000 of the change. The bills alone cannot establish a cause. The optional credit and workload plans have independent inputs.

For a private exercise run `python3 ../demo.py` and follow the [three Cedar months](../billing/monthly-review.md). Use fictional files only. Choose a numbered link or **View evidence** for the current finding. **Overview** opens a summary with a workspace link. The brief belongs to the reviewed version. Use the history when investigating a correction.

## Rules for an editor

- Put a material discrepancy before a trend. Keep currency, period, source scope, unknowns and the next check beside the finding. An invoice difference is unresolved until supported by evidence.
- Derive the relative change from comparable exact values with a positive prior amount. Suppress a percentage that rounds to zero or would misleadingly imply an exact 100% change. The exact amount remains available.
- Draw daily bars only for a supported complete step. Omit categories without observations. Never interpret missing rows as zero or combine forecast, invoice, direct AI and agent scopes.
- A return hint uses a membership, revision and comparison identifier for the current session. It cannot retrieve data or grant access. Resolve access and the comparison again on each request. A copied link still requires membership.
- Keep projected risk and scheduled minimums visible before planning controls. A minimum replaces lower spend on its day. Only the difference increases the forecast. Credits without a rate have no dollar estimate.

## Repeating the reading audit

Use isolated copies of baseline `3d2b9e65` and the candidate with the same fictional inputs. Install the repository browser test dependencies. For each, serve the public build with `python3 -m public.serve`, run the team demo separately, save March and April v1 in Cedar and leave the invoice gap open. Use the same daily and task plans for both runs. The comparison here used a measured March of 31 × USD 4,000, a projected USD 39,500 budget excess and 552,000 credits left. Dates and plan text can vary with the replay date.

Run the [same script](../../yawn/evaluation/brief100/read.cjs) from the candidate against each URL pair in turn. Replace the example ports and use a new output directory per run.

```sh
node evaluation/brief100/read.cjs /tmp/cedar-candidate http://127.0.0.1:55555/demo/ http://127.0.0.1:8770/
```

The [rubric](../../yawn/evaluation/brief100/protocol.md) predates the redesign. Counts use whitespace-separated rendered main text including content below the fold. Closed disclosures are excluded. The evidence measurement includes the page behind the dialog. Controls include rendered summaries and exclude their collapsed children on both versions.

| Starting view at 1440 × 900 | Words before | Words after | Controls before | Controls after |
|---|---:|---:|---:|---:|
| Public sample | 714 | 213 | 38 | 23 |
| Demo entrance | 131 | 86 | 8 | 8 |
| Month | 413 | 143 | 40 | 28 |
| Month outside current chapter | 377 | 111 | — | — |
| Direct AI evidence | 1,073 | 241 | 73 | 34 |
| Budget | 782 | 362 | 45 | 33 |
| Agent plan | 328 | 234 | 14 | 13 |
| Spending | 137 | 66 | 11 | 3 |

At 390 × 844 the revised agent plan adds six words and one link to put excess credits before the slider. The two original hero captures matched at both widths. The independent AI first reads scored 71 and 88 out of 100. After adjustments the second reviewer gave 92 on a familiar recheck. No human participants or speed claims. Invoice evidence, change evidence, the agent plan and brief remain two activations from the demo using direct routes. Optional scenarios take an extra step from the public sample. The budget remains long on mobile.

Keep the [provider limitations](../billing/azure-pair.md) in force. A synthetic pairing or a matching total with a missing date cannot prove compatibility with original provider downloads.
