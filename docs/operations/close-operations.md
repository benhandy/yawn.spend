# Operate and recover the monthly close rehearsal

Run the commands in this guide from `yawn/`.

Use a trusted machine, fictional accounts and isolated local PostgreSQL. Never serve a recovery target. The operator owns the machine and data custody. A workspace owner administers the selected team. Reviewers check accepted records and can answer only explicitly requested cases. No support login, hosted identity provider or production database is enabled.

## Open and check access

Follow [controlled staging](controlled-stage.md) for installation and the synthetic OpenID Connect provider. Use **Team → Review access and audit history** for the selected workspace. Check pending invitations, reviewers who can download and cases that lost their assignee. Remove a departed seat and assign its open work before recording the review. Check access again after ownership changes. Reconcile directory updates with the authoritative source before reactivation. See [access controls](governance.md).

The isolated sign-in uses the authorization code flow, a nonce, state, S256 PKCE and pinned signing keys in line with [RFC 9700 §2.1](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1). The default fixture uses only a test method. [SCIM resource versioning](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.14) motivates refusing conflicting updates. The [strict rehearsal](identity-check.md) applies that guard to a restricted SCIM endpoint and checks two proofs on a single trusted machine.

All new directory markers require a live owner under [forced PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html). The application role still supplies trusted session context. Identity, memberships and the audit table use application checks. Runtime audit grants permit SELECT and INSERT only. Record acting and affected seat numbers where known. Keep audit data after billing erasure to support incident review. Access snapshots and filtered history have separate scopes. Preserve independently controlled copies before any administrator-level repair. There is no immutable external archive, legal hold automation or automatic audit expiry. [OWASP logging guidance](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude) informs the exclusion of raw uploads, passwords, tokens and payment data from operator signals.

## Inspect the installation

Run the following in the matching local environment with the application and worker started as described in [runtime operations](runtime.md). For a managed stage use the stage supervisor's environment, including its separate control and receipt paths. Unset variables mean the separate single-host installation. Never point one instance at another's ledger.

```sh
python -m enterprise.runtime diagnose
python -m enterprise.runtime operations
python -m enterprise.ops alerts
```

The diagnose command preserves the readiness-only JSON contract. The operations command adds the measurements below. Both use the same readiness exit code. Read the additional signals even on success. Counts combine authorized workspaces and contain no tenant or account names. The import queue covers asynchronous statement jobs, excluding synchronous monthly previews. Event counters cover up to 24 UTC hour buckets and can drop samples when storage is unavailable. Backup file times are hints only. Restore verification checks authenticated times and the current deletion ledger.

| Signal | Operator action |
| --- | --- |
| Role, policy or migration check failed | Keep the service offline. Check the exact release, migration list and runtime grants. Never run the application as the migration owner. |
| Receipt unavailable or pending | Stop serving. Compare lineage and deletion records offline. Never create a replacement ledger for a populated installation. |
| Worker lease missing or oldest unfinished job over 60 seconds | Check the worker and PostgreSQL. Restore exactly one worker and inspect accepted history before resubmission. |
| HTTP denials, server errors or failed imports increasing | Review the local aggregate counters and selected workspace activity. Check membership and source scope. Do not log requests or relax validation. |
| Under 512 MiB available or storage unknown | Pause new imports with `python -m enterprise.ops pause`. Restore capacity and verify retained files, then resume with `python -m enterprise.ops resume`. This is a warning threshold, not a sizing guarantee. |
| Archive or checkpoint missing, future-dated or over 900 seconds old | Quiesce writers. Check custody and re-create a matching pair. Run a fresh isolated restore before relying on it. |

## Upgrade and recovery

Stop the web process, worker and publishers. Record the source commit, preserve private configuration separately and verify a pre-upgrade archive using the matching older checkout. Migrate and reapply grants via `bash enterprise/local.sh setup`. Check `python -m enterprise.runtime check` before allowing traffic. A failed migration leaves previously committed migrations in place. Reconcile the failing step while offline, rerun setup and verify existing report bytes, case history and blocked download permissions. A rollback needs the matched earlier code and database, fresh access review and replay of subsequent deletions.

Version 2 archives include a snapshot-time count and digest of ordered audit events. Verification compares those before deletion replay. Snapshot-time audit history excludes later operational actions. The separate checkpoint covers surviving accepted evidence, cases, versions and close decisions. Update it after an erasure. [Cold recovery](cold-recovery.md) describes key custody, rotation and stale archive refusal. Directory markers, identity bindings, pending imports and sessions are excluded. Recovery removes reviewer permissions and disables all users. Before any future cutover require a new authoritative directory baseline and independent reauthorization.

```sh
bash enterprise/rehearse.sh close
bash scripts/stage.sh verify
```

The first command uses a clean archive of committed HEAD and a disposable cluster. It issues a May brief, corrects the April basis, preserves a disputed finding and reopened investigation, verifies another company's signed-off close and replays a third company's deletion. It must reject the pre-correction archive, reproduce all three issued copies and the close receipt, and match the original audit records. The stage check separately exercises issuer interruption, database and worker restart, cold restore and key rotation. Run these on fictional records only.

The [frozen gate](../research/close-acceptance.md) allows at most 900 seconds for this local restore. Snapshot and checkpoint age must each be within 900 seconds. These bounds do not establish a production recovery point. The target deployment still needs independently administered backups aged at most 24 hours and a verified restore within one hour on target hardware. Follow the exercise and maintenance approach in [NIST SP 800-34 Rev. 1](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final). No production promotion or compliance claim follows from this rehearsal.
