# Return with the next bill

Run the commands in this guide from `yawn/`.

[Start the two previews](../workspace/business.md). Use fictional exports only. The original two-slot SQLite pilot and CLI remain separate. The PostgreSQL workspace holds one comparable series per business. Retain up to 36 current periods. No automatic eviction.

## Return to an open question

In the local team demo, open Aster Studio as owner. Compare the first two bills and plan an IT follow-up for South with a whole-bill threshold of 290000. Sign out. Open Aster as a reviewer. Spending brings the original question back above the latest comparison. South went from USD 200,000 to 177,000. The whole bill came to USD 291,000, above the threshold. These are separate checks. The change cannot establish a cause or verify savings.

Open the follow-up to check its original pair, then inspect the later evidence. Only an owner can choose the bill and record a status. Waiting and escalated questions stay open. Reviewing closes the check for the selected revision. A newer bill does not move that assessment.

The queue uses current workspace records, without tracking visits. It puts corrections first, then available later bills, then outstanding assessments and questions awaiting another bill. Open View all for the complete list. When several bills are available, the summary compares the reference to the latest, even if the previous assessment used a different bill. Missing provider evidence suppresses the movement.

A corrected follow-up bill requires a new assessment. If the earlier source changes, choose the comparison again. Replacing the reference bill itself retires its question with the superseded revision. Deleting the data removes the queue. No question, assignment or reminder sends a message.

## What changed this cycle?

Use the three sample links in an empty Aster workspace. Save in any order. The opening review uses the two latest billing dates, even after a correction to an older period. Pick another pair by start date and revision. The evidence tables give complete date ranges, format, source rows, control status and amounts. Read-only reviewers can change the comparison and download its brief.

| USD, five completed days each | Earlier | Later | South | North | Harbor | Net |
|---|---:|---:|---:|---:|---:|---:|
| Jan 26 → Feb 2 | 522 | 602 | +100 | −15 | −5 | +80 |
| Feb 2 → Feb 9 | 602 | 570 | −50 | +9 | +9 | −32 |
| Jan 26 → Feb 9 | 522 | 570 | +50 | −6 | +4 | +48 |

South fell by 50 on the matched Tuesdays of the last pair of consecutive bills. Its latest Tuesday still exceeds the first by 39.75. Ask for unit rates and usage before assigning a cause. No row establishes payment, ownership or savings.

Amounts remain exact throughout. Every new period must pass the existing comparison rules against every other current period. The owner attests to consistent accounts, units, aliases, filters and terms. Different currencies, unequal lengths, partial overlap and missing dates remain holds. A 28-day and a 31-day month cannot be compared here. Use equivalent complete windows and disclose their dates. Do not invent zeroes, alter controls or discard days to imply a full-month comparison.

Exact dates select a correction. A new primary key and incremented revision replace the old projection atomically. Old content is removed. Existing pair URLs bind both original IDs. Unrelated additions or corrections leave the pair usable. A stale pair, missing ID, duplicate choice or reversed order cannot silently switch the exported figures. Retrieve a fresh link from the review. Previously downloaded copies stay outside recall.

## How a preview works

1. Authentication and the owner seat precede multipart processing. The local server bounds request size. A session-signed UUID identifies the upload. Repeated delivery while queued or running reuses the same job only for identical bytes and type. After processing, resume from Recent imports. No projection travels in a hidden form.
2. PostgreSQL stores a Fernet-encrypted quarantine payload bound to business, UUID, generation and stage. The random local key lives under private/enterprise/import.key. This trusts the single-machine operator. The application and worker use the non-owner runtime role. The job policy and seat checks supplement the existing revision policy. Raw data and filenames stay out of application logs.
3. One worker is launched by the start script. Each claim locks the business briefly, takes a 30-second lease and releases the transaction before parsing. One running job per business, three active jobs and 50 submissions per rolling 15 minutes. The worker scans active owners, which suits a small local rehearsal. A transient failure or expired lease allows one retry. Restart a stopped worker with `python -m enterprise worker` only after confirming the original stopped.
4. A fresh child receives bytes over a pipe. It has a clean environment, closed inherited sockets, CPU limits of 4 seconds soft and 5 hard, an 8-second wall budget and 256 MiB RSS sampled every 50 ms. Linux also limits address space and uses libseccomp to deny socket creation. macOS uses sandbox-exec to deny networking, private-directory reads and file writes. These are local controls. The macOS memory limit is sampled, and neither platform provides a dedicated hosted tenant container. XLSX checks include 256 entries and 64 million expanded bytes. See [the existing decoder](../../yawn/evidence/tables.py) and [OWASP upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).
5. A current claim can publish a hold, ready preview or duplicate. Duplicate uploads release capacity immediately. Failed, held and canceled imports leave accepted evidence alone. Check again manually if scripting is disabled. For a hold, correct the export at its source. Review and save within 15 minutes of upload. The session, active seat, role, business generation, dates and scope are rechecked. A retry of an accepted job returns only its still-current revision.
6. Expiry blocks access. The next worker sweep or owner lookup cleans old jobs, including messages that can contain disputed amounts. If the worker is down, cleanup can lag. A corrected or newly saved period invalidates other pending work conservatively. No original survives successful processing in the active job. No external provider, mail service or task broker is required.

## Migration, deletion and recovery

Run `bash enterprise/start.sh` with previous previews stopped. Migration 0003 adds jobs, a membership deletion cascade and row policy. Existing periods are unchanged. Never run an old two-slot web process against a business with three periods. Stop web and worker before rollback. Restore a compatible snapshot in isolation and verify the deletion ledger before serving. Reversing the job migration discards pending imports.

A confirmed billing deletion advances the generation and clears jobs and revisions in one PostgreSQL transaction. The audit retains minimal actor, business, timestamp and action data. A separate SQLite ledger at private/enterprise/deletions.sqlite3 records the newest receipt per business. Keep it outside database backups and preserve it across restores of the same database lineage. A pending receipt without a matching audit record blocks startup for manual reconciliation. Inspect database commit evidence before resolving it. Never delete the ledger to clear a warning.

For a restored copy of the **same cluster lineage** with a trusted current ledger, keep both services stopped. Verify business IDs and the ledger independently. If a confirmed receipt is missing from the restored audit trail, run `python -m enterprise replay_deletions` against that offline copy. This removes all restored billing data for affected businesses. Run again to verify idempotence. Inspect histories and access before release. Audit loss or mismatched lineage requires operator investigation. Phase 4 requires a bound ledger and an independent checkpoint for [offline recovery verification](../research/private-beta.md). Simultaneous rollback of every local control remains outside this assurance. No automated backup, secure disk erasure or production recovery guarantee is provided.

## Reproduce and extend

Follow [the verification instructions](../workspace/business.md#release-and-next-decisions). The [independent expectations](../../yawn/enterprise/test_periods.py) cover all six input orders. The [browser journey](../../yawn/enterprise/journey.cjs) includes restart, a held replacement, the third bill, an invited reader, two same-name businesses, correction of the middle bill and reviewed deletion. [Queue tests](../../yawn/enterprise/test_jobs.py) exercise lease loss, retries, late completion, removal, rollback and simulated restore.

On a local Apple Silicon run, five parser samples per fixture gave medians of 65 ms for the first CSV, 67 ms for the XLSX and 68 ms for 500 synthetic rows. Comparing one 500-row file against 35 dense windows took 235 ms. These measurements inform conservative local limits. They are neither throughput guarantees nor participant evidence.

Phase 4 adds [local backup verification and operational rehearsals](../research/private-beta.md). Independently managed receipt storage, hosted worker isolation and identity assurance remain open. Hosting, external invitations, provider access, real files and spend remain separate decisions.
