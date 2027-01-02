# Rehearse loss of the local app

Run the commands in this guide from `yawn/`.

Run `bash scripts/stage.sh verify` after [setup](controlled-stage.md). Only synthetic fixtures and trusted operators. This exercise serves no restored data.

1. On a new cluster only, reverse migrations to 0015, prove refusal and migrate forward. Stop writers for a custom-format snapshot. Delete a business through the app and refresh the independent reconciliation checkpoint.
2. Stop web, worker, issuer and database. Move the disposable application state, including the socket file, out of its expected location. A fresh process receives only PATH and four location variables. It uses an ephemeral Django configuration and a missing socket until it has a new target.
3. Restore transactionally in a new Unix-socket-only cluster, suppress transient data and access, replay deletions, compare policy and accepted records, check role isolation and disable every user. Discard the target.
4. Rotate just this archive and checkpoint to three new, empty private directories, retaining the old pair. Restore the copy to a second cluster using only the new archive key. Reconcile the live receipt ledger and recheck the originals. Return timings and counts only. The verification cluster is disposable. The original rehearsal is brought back only to finish browser assertions.

## Verify a specific trusted local snapshot

Use the matching reviewed code and PostgreSQL tools. Set absolute, non-overlapping private directories (0700) in YAWN_ARCHIVES, YAWN_RECOVERY_KEYS and YAWN_CHECKPOINTS. Set YAWN_RECEIPTS_FILE to the independent private receipt file in a fourth directory. No Django settings module. Keep all mounts and their parents operator controlled, with writers stopped. Never restore a third-party dump. [PostgreSQL warns that restore executes code from the source](https://www.postgresql.org/docs/current/app-pgrestore.html).

```sh
python -m enterprise.cold_recovery "$reference"
python -m enterprise.cold_recovery "$reference" --rotate-to "$archives2" "$keys2" "$controls2"
```

Use fresh empty destinations for each attempt. [MultiFernet rotation](https://cryptography.io/en/latest/fernet/#cryptography.fernet.MultiFernet.rotate) preserves time. No archive can be refreshed by rotation. Either snapshot or checkpoint older than 900 seconds, clock reversal, missing or changing custody, lineage mismatch, missing deletion records or inventory drift blocks acceptance. Treat any partial or failed output as quarantined. Never repoint live paths or destroy original keys. A successful result is still **promoted=false**.

Treat even encrypted dumps as sensitive. Disabling access on the isolated target leaves account fields and any stored password hashes in every retained dump. The 900-second check limits verification age. It does not expire retained archives or remove their contents.

Snapshot age measures the possible window of unrecorded changes. No recovery point is promised. Inventory covers accepted business records only. Credentials, reviewer grants, sessions, queued imports and connector configuration require separate rebuild and authorization. Reconcile post-checkpoint writes and current deletion receipts before any future promotion. Require independently administered immutable versions, key service and receipt log, audit of retained copies, clean-host restore, reissued grants, separately approved cutover and reversal. Local directories on a single machine cannot prove those properties.
