# One charge or two?

Run the commands in this guide from `yawn/`.

**Local rehearsal only. Customer admission remains closed.** A repeated line is a question for the owner. No file is edited, deduplicated, consolidated or approved by the application. A source decision records what the owner reports. The system cannot authenticate a ledger or infer ownership from an amount.

## Walk through the decision

Use [the local preview](business.md) with a fresh fictional business. Never submit a real bill or posting identifier. Give a second fictional account a reviewer seat. Start each scenario in its own empty workspace.

1. Save [the first bill](../../yawn/evaluation/duplicates/baseline.csv) and return with [the ambiguous export](../../yawn/evaluation/duplicates/ambiguous.csv). Both matching rows show Pine USD 12.25. Compare posting references outside the application.
2. If a single posting was repeated, obtain a fresh source export listing it once. Select **One posting repeated** and upload [the corrected bill](../../yawn/evaluation/duplicates/corrected.csv). The new total is USD 32.25, down 7.75.
3. In a separate business with evidence of two postings, choose **Two separate charges**. Try [the conflicting control](../../yawn/evaluation/duplicates/wrong-total.csv). Return to the original check, then upload [the regenerated daily export](../../yawn/evaluation/duplicates/consolidated.csv). The new total is USD 44.50, up 4.50.
4. Without independent records, choose **Leave unresolved**. The previous USD 40.00 bill remains current. Never remove a charge or a printed total to get through a hold.
5. For either accepted bill, ask the reviewer to open Source evidence, check the decision and cross-check Pine using row 3 in each accepted file. Rows 3 and 4 in the earlier held file explain the decision. They are not the two accepted citations. Download the exact brief and compare it before sharing.

The [sealed exercise](../../yawn/evaluation/duplicates/README.md) defines all three outcomes in advance. Only two scenarios supply the evidence needed to resolve them. Report two supported resolutions and one abstention. A failed retry remains part of its original case. Keep [Phase 5](paid-pilot.md) at 3/4 eligible successes. Never substitute synthetic completions for customer retention, payment or trust evidence.

## What the service enforces

- The ordinary parser still stops duplicate charges. In its isolated child, a single pair of equal positive amounts on the same date, provider and currency can open a source check. For [larger and multiple groups](groups.md), both exports need printed controls. Zero amounts, unusable controls and ambiguous collisions may require manual regeneration. Check each original source first.
- A separate submission needs an affirmative owner decision, a new export and a matching printed Total. The same bounded parser and comparison rules apply. A supplied original control also constrains the permitted result. Currency, alias, date, amount and multiplicity must match for every unrelated charge. Only row order, supported format and decimal padding may vary. The changed row must equal exactly one or two original amounts, using integer trillionths.
- The held job replaces raw bytes with encrypted row coordinates, date, alias, amount, currency, format and order-independent candidate fingerprints. The fingerprints compare contents and provide no proof of origin. The child job stores a scoped parent UUID and choice. Each job expires 15 minutes from its own submission. The source must still be current at enqueue and publication. A checked preview has its own confirmation window. Worker or owner access cleans expired jobs. Billing deletion clears all jobs. No import jobs enter the logical recovery archive.
- Only the active owner can submit, retry and save. A signed form, membership, PostgreSQL scope, generation and worker lease bind the path. Failed retries return to the check while it remains current. Unrelated uploads use ordinary validation and cannot claim a source decision. A separately uploaded file cannot prove it came from an earlier hold. No persistent blocklist of held charges exists.
- The accepted revision keeps the decision, prior row numbers and format, and the current source coordinate. The original held file cannot be reconstructed. Reviewers see those references and the owner's attribution. Posting IDs remain with the scorer. Audit actions identify the decision category. An identical ordinary re-upload preserves the existing decision. Corrections retire old links. Previously downloaded files remain outside the service.

## Close a rehearsal

Open Team → Review access. Inspect actual names in Team. Download a snapshot before changing access. Complete the final review, cancel unused invitations, remove reviewer seats, and confirm the prior reviewer cannot reopen the brief. Transfer ownership first if another owner will continue. Only erase billing data when the agreed disposition authorizes it. Reopen the access review afterwards.

The owner-only JSON contains a workspace number, time, current counts and the last 50 events with a truncation flag. Unknown actions are redacted. It excludes actor names, amounts, provider aliases and receipt references. A fresh download is itself audited after the snapshot. Billing deletion also clears pilot progress and follow-ups. An empty workspace still has an owner and audit history. It does not establish account closure, backup expiry, removal of downloaded copies or a deletion certificate.

## Verification and rollback

With the [workspace dependencies](business.md) and the Chromium versions pinned in the offline workflow, run these from a committed checkout.

```sh
. .venv/bin/activate
bash enterprise/rehearse.sh duplicates
bash enterprise/rehearse.sh cycles
bash enterprise/rehearse.sh
```

Optional CYCLE_OUTPUT should point to a fresh absolute private directory per browser run. The first command uses three fictional businesses and six seats. It verifies two mismatches, source-linked retries, citations, brief limits, permission removal, deletion and an unresolved outcome. The second preserves the earlier cohort. The third stops its disposable source, rejects a stale backup, restores two newer snapshots and compares the corrected review and source decision brief byte for byte.

Stop the application and worker before applying migration 0005 through the normal launcher. It adds two nullable columns to temporary jobs. Existing accepted rows need no rewrite. Before rollback stop writers, finish or cancel jobs, allow the expiry sweep and check for remaining jobs. Reverse to 0004 only in a compatible disposable checkout. An older application can omit the source decision when rendering a saved review. Keep decision-bearing workspaces offline until a compatible reader is restored. Never restore an older database over current revisions or deletion receipts.

## Admission decision

| Gate | Local evidence | Remaining owner decision or external evidence |
|---|---|---|
| Finance | Same input supports opposite outcomes only after a separate source decision and control. | Finance owner approves supported scopes, actual input fit, escalation and human verification. |
| Access and exit | Revocation, billing purge, bounded snapshot and restored decision exercised. | IT approves managed identity, MFA, cross-instance revocation, region, support access, audit retention and actual account closure. |
| Recovery | Isolated comparison and deletion replay. | Operations assigns independent key and receipt custody, protected checkpoints, monitoring, cutover authority, incident cover and tested recovery objectives. |
| Assurance | Local tests and independent agent review. | Qualified independent human assessment, privacy review, consent and contractual approval. |
| Purchase | [Observation and renewal protocol](paid-pilot.md). | Project owner separately approves outreach, offer, price, duration, payment, support and exit terms. No commitments exist. |

No hosted identity, provisioning, billing automation, live connectors or spend enforcement have been enabled. Defer them until buyer requirements and separate authorization exist.
