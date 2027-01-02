# Reissue a monthly financial review

Run the commands in this guide from `yawn/`.

The authenticated, local team workspace can preserve exactly what a monthly brief said at a point in time. Use fictional data only. The public tour is read-only. The [offline analyzer](../analyzer/browser-intake-update.md) produces personal working copies. It cannot issue a workspace report or contact another person.

## Rehearse a correction after close

1. Run `python3 ../demo.py` from this version of the repository. At **Cedar Research**, open the **Review desk**. On a new workspace choose **Review a bill**. Try the March baseline and save it. Under **New review**, preview and save April in three parts. Confirm the files, scope and totals before saving.
2. Look up April’s USD 7,240 pretax difference. Inspect the source rows. Use **Investigate** to assign the [invoice check](cases.md), allow one independent finding, then sign out and open the same workspace as the reviewer. Record your conclusion. Switch back to the owner to resolve it or request clarification.
3. Save May *before* correcting April. Confirm USD 186,500 of direct AI charges, up USD 6,500 over April. Select **Issue May brief**. Download the text. Review the first page of the printable version, including the April difference. Issuing saves a copy locally. It sends nothing and authorizes no payment.
4. Reopen April in the desk. Choose **Update invoice**. For this example use the [revised Azure control](../../yawn/evaluation/multi95/example/azure.json), also available under **New review → Sample files and invoice correction**. Check the pretax amount of USD 189,000. Confirm the correction and save it. A matching subtotal cannot prove the original file was complete.
5. Follow **Review the impact** or open the desk. The previous April invoice case reopens. Unaffected evidence stays reviewed. Check the comparison against May issue 1 and review the current case status. Run **Reissue May brief**. Compare the two downloaded documents and reopen issue 1 under **Issue history**. The old text remains unchanged. The workspace labels it superseded.

## Which record is authoritative?

- **Source evidence.** The parser checks the original files. The workspace retains accepted normalized rows, source coordinates, scoped identifiers, submission and part digests, and validated invoice fields. Raw originals are discarded. Retain the originals separately under your records policy. A digest identifies the submitted bytes and cannot authenticate a supplier.
- **Accepted review.** Each accepted delivery or invoice correction creates a new review row. A billing period can have several source revisions. Incompatible account identities cannot support a comparison. File holds leave saved rows unchanged.
- **Working copy.** Downloading a draft recomputes the current review. Its filename identifies the review, comparison and signed material. Sharing a workspace review link and issuing a document are different actions. Historical comparisons use recorded revision identifiers. Older records without saved comparison metadata cannot reconstruct that missing history.
- **Issued copy.** Owners issue from the latest review. A new issue requires changed content. Its workspace, provider, period, issue number and source review ID form the visible identifier. The immutable text includes both source references where relevant, saved and issue times, validation scope, material changes, open amounts and the structured reviewer record. Case questions and free-text notes stay in the workspace. Download access is checked again at read time. The print view displays current supersession status alongside the preserved text.
- **Subsequent changes.** A corrected adjacent source, a changed structured finding or a changed separate plan may require a refreshed copy. The desk distinguishes these causes. An estimate remains separate from a closed bill. Reports cannot recall an earlier download or update a PDF on someone else’s machine.
- **Concurrency.** The signed submission binds the session, seat, workspace generation, source selection, current output and predecessor. The server regenerates and compares this information under the workspace lock. A stale or replayed request gets a conflict. Refresh before retrying. Preview and issue operations never replace an existing issued document.

## Limits and operator notes

Local monthly intake accepts one closed USD month, including supported Azure MCA ActualCost or finalized legacy AWS CUR files or the [supported AWS Data Exports projection](financial-intake.md). Check [delivery rules](deliveries.md) and [invoice compatibility](monthly-review.md). The local ceiling is 32 parts plus a manifest, 34 files total including any invoice, 160 MB uploaded, 768 MB expanded, 320 MB per ZIP member, 1,000,000 rows, a 28 MB evidence index and 1,000 groups. Limits can bind independently. In local mode the invoice has a dedicated slot even at 32 parts. A workspace can hold up to 60 cost revisions within the separate local 96 MB page storage control. A single invoice API JSON is limited to 200 KB. PDF text supplies hints only.

New monthly AWS records retain the source line ID and usage interval. Billing version changes within a delivery, repeated IDs, unsupported charge meanings and mixed billing scopes are held. Distinct IDs can represent concurrent usage. The workspace checks the union of UTC intervals on each reported account, service and day. Missing intervals prevent invoice pairing. An original replacement with the same charges can restore missing intervals without changing the amounts. Previously saved rows have no retroactive sub-day evidence. Full coverage of observed intervals still cannot establish whether other services were excluded.

### Upgrade and recovery

The isolated demo applies migrations and grants at startup. In a disposable developer cluster use the repository environment and `bash enterprise/local.sh setup`. Migration `0020_review_cases` creates investigations, activities and responses. Migration `0021_brief_issue` creates the issue register. Neither rewrites previously saved reviews or infers prior issuance. Apply the accompanying runtime grants after schema changes. Verify forced row-level security, owner-only issuance, reviewer response scope, and membership and export revocation. The runtime has no UPDATE grant for issue text, case events or responses.

Backup inventory covers all four new tables. Workspace erasure and closure remove the register, cases and their history along with monthly evidence. Review deletion counts and protect separately downloaded copies. To roll back with data, restore a compatible, verified backup using its matching code and receipt ledger. Reversing the migrations drops the new history. Local tests do not establish production recovery, legal hold or retention compliance.

### Repeat the checks

- On an isolated PostgreSQL test cluster, run `python -m enterprise test enterprise`. In a fresh demo with Playwright and axe-core installed, run `node enterprise/issue_check.cjs http://127.0.0.1:PORT/demo/ OUTPUT_DIR chromium`. Use the printed port and an existing output folder. This writes fictional data. Use a fresh demo for each browser.
- For the separate [forecast](../budget/budget-monitor.md), [service statement](service-close.md) and [AWS invoice](invoice-review.md) checks, follow the respective guides. Their downloads are working copies. Issuance and case permissions apply to the saved monthly review route.
