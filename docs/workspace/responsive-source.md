# When the ledger arrives

## Protocol fixed before the run

Run the original five businesses first. Keep the sealed panel, exports, clean Opal file restriction, eligibility and expected outcomes unchanged. No answer from billing means Opal has to stop. The original pilot cannot exceed 75% under that constraint.

Run a **separate** cohort against new disposable storage, changing one condition. A fictional billing custodian now answers a specific request for the duplicate group. This tests product capability conditional on evidence availability. It cannot estimate the frequency of real replies or prove that the UI improved human performance. Never pool the runs.

- Use the same ten seats, first bills, holds and answer key. Keep Vale visible but excluded for unequal dates. Require the same citations, review match, offset, movement, brief and isolation checks.
- Stop at Opal. Verify the reviewer still has the original bill, no comparison and no access to the owner's recovery. Request only the affected source rows and a replacement with an independent printed total. Leave the page and return through recent imports. Withhold the original clean second file throughout.
- Source ledger specification, independent of the exported rows and score key. August 2024, USD. A single settled posting each day. Shore charges 525 cents per day except on August 12, when the only posting is Lark for 7000 cents. The source export index maps lines 13 and 14 to that one posting. Statement control 22750 cents. Never infer a count from arithmetic. Require a fresh file and owner attestation. No posting identifiers in the app.
- Count an external reply as assisted even when automated. Success requires all four eligible comparisons through the brief. Report first-pass, unassisted, recovered, stopped and excluded separately. Keep the target at 80%. Time from upload through match excludes human waiting. For an even count average both central times.
- A successful rehearsal cannot authorize intake, pricing, outreach, hosting or payment. Keep the [pilot decision sheet](paid-pilot.md) in force.

## Reproduce

Follow the [clean setup](enterprise-release.md) and install the pinned browser tools. Use an activated environment at `yawn/` with PostgreSQL server tools on PATH. The harness uses committed code, so finish edits before running it.

```sh
export CYCLE_OUTPUT="$(mktemp -d)"
bash enterprise/rehearse.sh cycles && bash enterprise/rehearse.sh responsive
printf 'Results in %s\n' "$CYCLE_OUTPUT"
```

Read scores.json and responsive.json separately. Both runs verify the sealed inputs and remove the withheld file inside the temporary archive before opening Chromium. The synthetic custodian checks the draft’s source coordinates and returns a regenerated file. The owner checks the count and attests manually in the UI, simulated by the harness. Timing excludes screenshot and accessibility capture. No request is sent or stored separately. No schema change. The code can be reverted with the existing data intact.

## How to rehearse by hand

1. Sign in as owner. Save the first fictional export and reopen it as reviewer. Check currency and completed day count before preparing the next bill.
2. Use the held file. Compare the unsent draft with the original rows. Keep posting identifiers outside the app. Without ledger access leave the bill unresolved. A printed total alone cannot establish posting count.
3. Return using **Resume CSV check**. If the 15-minute window has passed, resubmit the original held file first. Choose the confirmed count and inspect the fresh preview. The reviewer should still see only the first bill.
4. Save, cross-check both row citations as reviewer, then verify the mapping in the downloaded brief. A correction describes evidence supplied by the owner. It does not authenticate the ledger.

## Decision

| Synthetic condition | Eligible success | First attempt | Unassisted | Holds recovered |
|---|---:|---:|---:|---:|
| Original, no reply | 3/4 | 1/4 | 2/4 | 2/3 |
| Billing responds | 4/4 | 1/4 | 2/4 | 3/3 |

Before any authorized human study, identify who can retrieve ledger references and who can regenerate a statement. Measure time waiting for evidence separately from time operating the product. Keep unanswered requests and abandoned eligible bills in the denominator. Record help from billing separately from product support. Preserve the same criteria when a buyer has no custodian.

See the [owner-led recovery study](../research/owner-review.md) for the separate condition where the owner already has ledger access.
