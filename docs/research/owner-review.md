# Can an owner finish without help?

Run the commands in this guide from `yawn/`.

## Protocol fixed before implementation

Keep the frozen and billing-response runs intact. The first has no ledger response and the second counts a custodian response as assistance. Both have a scripted intervention for Reed. Each has two unassisted completions in four eligible businesses. Never pool these results.

Run a third condition with the same sealed five businesses, ten seats, first exports, held exports, equal-duration rule, answer key and 80% threshold. Four eligible pairs means all four must succeed to exceed 80%. Vale remains visible and excluded. Never use a recovered result to change first-pass success.

In this condition each owner already has read-only access to their own fictional posting ledger before starting. No operator, scripted hint, engineering repair or custodian reply may enter the self-service numerator. A separate reviewer is still required by the task. The simulated reviewer calculates their own answers from visible rows before checking against the sealed key. This measures scripted workflow feasibility under a different access assumption. It cannot measure human discoverability, demonstrate a causal uplift or establish willingness to pay.

### Source records

Generate each owner's entire 31-day book before opening the first bill. One settled posting daily. Day 12 replaces the ordinary posting. Statement controls are separate. No posting reference may be uploaded. Remove all three withheld replacement files from the disposable archive before the browser starts.

| Source | Month | Ordinary posting | Day 12 | Statement |
|---|---|---|---|---|
| Lake | January 2026 | Haze EUR 8.00 | Oak EUR 170.00 | EUR 410.00 |
| Reed | August 2026 | Frost GBP 11.20 | Pine GBP 90.90 | GBP 426.90 |
| Opal | August 2024 | Shore USD 5.25 | Lark USD 70.00 | USD 227.50 |

Opal's export index maps lines 13 and 14 to the same posting. Missing or mismatched references must stop the check. Without an index, identical amounts and a plausible statement cannot decide. Exercise this negative control before the successful owner path. Reed's missing date must be found in the ledger. A source gap must never be filled with an inferred zero. Lake requires an independently balanced statement. Re-export full source periods only. Keep the prior bill visible until explicit save. Require both citations, offsets, reviewer match and redacted brief for credit.

## Running the study

Follow [local setup](../workspace/enterprise-release.md) and install the pinned Chromium tools. With the checkout committed and Python environment active, run

```sh
export CYCLE_OUTPUT="$(mktemp -d)"
bash enterprise/rehearse.sh cycles
bash enterprise/rehearse.sh responsive
bash enterprise/rehearse.sh owner
printf '%s\n' "$CYCLE_OUTPUT"
```

Read scores.json, responsive.json and owner.json independently. The existing assisted runs continue to count the prompt and any billing reply. The owner run uses only pre-existing source access, the on-screen guidance and the normal upload and preview paths. The browser driver is scripted. It can check that guidance and controls exist and function, but cannot establish how often real users will find them. The simulated books and export capability live in the test harness only. The product cannot fetch ledger records.

Use **Explore a worked example** in an empty owner's workspace to inspect Aster without importing any data. On a held bill use the ledger instructions when records are available. Otherwise expand the unsent request and leave the hold unresolved. A fresh upload following a missing date or inconsistent statement is evaluated independently. It does not authenticate an export or bind it to a previous file. Duplicate resolution still requires the original source check and a fresh export with a printed total.

No migration. Revert the feature commits in reverse order to remove the rehearsal and guidance. Keep the [paid pilot criteria](../workspace/paid-pilot.md) intact. In any future approved study, record source access before the first bill and keep all eligible participants in the denominator, including those who lack access.
