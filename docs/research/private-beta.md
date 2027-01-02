# Private beta decision record

Run the commands in this guide from `yawn/`.

**Decision on 22 December 2026 — Keep customer admission closed.** Run only with fictional businesses on a trusted computer. This release provides local operating checks and recovery evidence. It does not establish a hosted service or authorize processing customer files. See the [independent control assessment](control-review.md), [workspace boundaries](../workspace/business.md) and [recurring financial contract](../billing/recurring.md).

## What an operator can now prove

| Decision | Evidence required to pass locally | Remaining gate |
|---|---|---|
| Restore a correct bill | Three real logical restores with the source stopped. Block the pre-correction copy. Match the corrected EUR 241 → 210 review byte for byte in both later copies. | Sustained recovery objectives, protected off-machine checkpoints and clean-room cutover |
| Honor deletion | Reapply the later USD deletion to the middle copy. Confirm the newest needs no replay. Reject missing or unrelated ledgers. | Protected receipt custody, independently enforced retention and expiration |
| Keep access closed | Exclude queues, sessions and invitations. Clear passwords and drop reviewer seats. Disable all accounts before destroying the target. | Reconcile authoritative directory membership, owner transfers and support permissions before any release |
| Process a busy queue | Submit ten fictional files concurrently across four businesses. Check eight ready results and two actionable holds. Prove saturation and retry. | Repeated network tests at anticipated volume, storage quotas, alert delivery and staffing |
| Stop and recover | Pause imports, cancel late completion, keep approved reads available, test restart and resume. | Named incident commander, independent authority to reopen, approved communication channel |

Run from a clean disposable checkout with the [workspace prerequisites](../workspace/business.md) and PostgreSQL client and server utilities of the same major release. Use a supported PostgreSQL version for new installations. The original Mac rehearsal used a pre-existing isolated 14.16 installation. CI uses Ubuntu's local PostgreSQL packages. The [release lock](../../yawn/enterprise/requirements-3.13.lock) enumerates CPython 3.13 wheels for macOS arm64 and glibc Linux x86-64 with SHA-256 from PyPI release metadata. The dependency list includes Django and its helpers, psycopg and its binary package, cryptography and its C bindings, and psutil. Platform packages and the browser toolchain are separate dependencies. This is not a bit-reproducible OS image.

```sh
. .venv/bin/activate
python -m pip install --only-binary=:all: --require-hashes -r enterprise/requirements-3.13.lock -r enterprise/requirements.txt
bash enterprise/rehearse.sh
bash enterprise/verify.sh
```

The recovery script creates an empty checkout from committed HEAD, a source cluster and fresh temporary targets. It never needs the active database. The other script uses the checkout's own disposable state and requires ports 8770 and 8771 to be free. Run the original financial and browser gates per [CONTRIBUTING](../../.github/CONTRIBUTING.md) as well. Any failed financial, isolation or deletion invariant blocks the release even if timings pass.

## Backup and restore runbook

1. Stop all writers, including workers. Keep the private PostgreSQL socket running. Confirm the source is trusted and authoritative. Check current memberships, dates, scope and unresolved receipts. Never use this workflow with a dump from an untrusted environment. PostgreSQL [warns that restores execute source-controlled SQL](https://www.postgresql.org/docs/current/app-pgrestore.html).
2. Run `python -m enterprise.recovery snapshot`. Record its generated reference privately. This also writes an encrypted reconciliation checkpoint of current revision identities, full evidence digests and receipt references. With a later known-good source, `python -m enterprise.recovery checkpoint` advances just that comparison record. Never checkpoint a restored or disputed source to clear a mismatch.
3. The custom-format [pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html) archive is encrypted and authenticated with [Fernet](https://cryptography.io/en/latest/fernet/). The local 64 MiB limit applies to the compressed dump after generation. The process holds plaintext in memory. Use only small synthetic datasets. The backup includes billing projections, identifiers, account addresses, password hashes, memberships and audit records. Plaintext login files, recovery mail, queued imports, invitations and sessions are excluded.
4. Keep `private/recovery/<reference>.backup`, `private/enterprise/recovery.key`, `private/recovery-control/current` and `private/enterprise/deletions.sqlite3` separate. Keep the local socket metadata file for settings initialization. The local operating account controls all of these. Prior to hosting, require isolated key administration, off-host immutable receipts and current checkpoints with a separate custodian, retention and expiry monitoring. Simultaneous rollback or loss of all local copies cannot be ruled out.
5. Run `python -m enterprise.recovery verify REFERENCE` with the generated UUID, even when source PostgreSQL is stopped. The verifier creates a **new, private Unix-socket cluster**, checks archive identity before restore, restores in one transaction and checks the target role, socket, row policies and ledger. It strips access, runs deletion reconciliation and compares all remaining period data with the separate checkpoint. It destroys the temporary cluster on exit. No serving process points to the target. No automatic replacement or release path exists.
6. An outdated correction, unavailable key, absent or inconsistent receipt, unconfirmed deletion, unknown tenant or failed reconciliation means stop. Preserve the last verified evidence and escalate. A successful verifier result still requires independent review of the checkpoint's currency, seat list and retention deadlines. Never copy an old password file or database back over a live instance.
7. After an approved synthetic rehearsal, remove disposable archives under the agreed test retention procedure. The snapshot command has no scheduled frequency or automatic rotation. The end-to-end drill uses temporary archives removed on exit. Logical deletion does not erase previous backups, WAL, local downloads or physical media. Do not promise a deletion deadline before agreement and implementation.

**Migration and rollback.** Migration 0004 adds one database lineage. First upgrade binds the existing deletion ledger only if legacy audit receipts are represented. If initialization stops, keep services offline, reconcile the original ledger and investigate before proceeding. Never manually regenerate a missing ledger. Rehearsal used Phase 3 with a USD deletion and retained EUR 240, upgraded, read the same records with the previous code in a stopped-writer context, then returned to the candidate. Leave the additive schema in place for a read-only rollback. Reversing 0004 would discard the identity. Do not resume writes on older code or silently rebind the ledger.

## Incident and support exercise

**Operator tools.** Run `python -m enterprise.ops status` on the private host to read counts and mean/peak latency by category. These are local best-effort hourly aggregates for the current UTC hour and previous 23 hours. Older buckets are removed on the next write. They contain no filenames, amounts, provider names, request URLs or actor labels. Tenant audit records separately preserve business, actor, time and action for membership changes, reviews, previews, import acceptance, brief generation and deletion. A generated brief is not proof of delivery. Failed telemetry and database outages can leave gaps. There is no paging integration.

**Scenario.** A finance owner reports an import delay as another user receives a hold. The first responder records the time, operation and affected business reference. Never request a password, bearer link, bill or unredacted screenshot. Distinguish a rejected control total from a stalled worker using aggregate queue delay, retry, ready, failed and held counts. Escalate a wrong financial result or possible disclosure directly to the incident lead and suspend access. No external notices in this rehearsal.

- For isolated import service degradation, run `python -m enterprise.ops pause`. It blocks intake, claims and acceptance at their next checks. A parser already in flight can finish but its late output is canceled when observed during pause. The switch is cooperative. Work past the final check may commit. Read access and deletion remain available. Expired previews must be resubmitted.
- For isolation, deletion or accounting incidents, **stop both HTTP and worker processes**. An import pause alone does not restrict reads. Preserve approved event records, reconcile saved revisions and perform the offline drill on trusted copies. A simulated purge failure returned 503 and emitted the purge-failed signal. A failed purge cannot be described as a completed erasure.
- Require a decision log with incident ID, start and detection times, affected boundary, authorized owner, containment, checkpoint, independent retest, unresolved impact and approver. After verified recovery run `python -m enterprise.ops resume` only for an approved environment. Check an import and its original rows. Customer messaging and any notification deadline require designated approvers.

## Buyer questions and decisions

| Question | Current answer |
|---|---|
| What can a partner evaluate? | Proposed two-cycle review with one owner and a reviewer, plus an optional third comparison. Comparable daily charge exports only. Today the demonstration is fictional. |
| Which systems receive data? | Local Django, PostgreSQL, parser and operator-controlled files. No live provider, hosted identity, remote notification or approved customer subprocessor. |
| How can a customer leave? | Owners can clear billing records. Download reviewed briefs first. Briefs omit aliases and are not a full source export. Account removal, portable export, copies and backup expiry need an agreed procedure before onboarding. |
| Is access independently assured? | A separate AI reviewer assessed selected ASVS controls. No external audit, human sign-off, certification, legal conclusion or service commitment. |
| What does it cost and who supports it? | No approved price, paid resource, support window, response promise or on-call contact. Enquiries remain local drafts. |

**Decisions reserved for the project owner.** Name the accountable operator, independent security reviewer and privacy lead. Approve the hosting architecture, managed MFA provider, data region, subprocessors, key custodians, budget and incident contacts. Set retention and cancellation terms, export obligations, pricing, hours and response targets. Require evidence on the approved target environment before separately authorizing named partner invitations. Keep beta access closed in their absence.
