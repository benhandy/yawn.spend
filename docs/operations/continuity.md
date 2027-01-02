# Recovery, rollback and local alerts

Run the commands in this guide from `yawn/`.

Use only fictional workspaces on a trusted machine. These procedures extend the [private beta runbook](../research/private-beta.md). They do not authorize promotion, deployment or customer admission.

## Run the proof

From committed source with the [local workspace prerequisites](../workspace/business.md), run the following.

```sh
. .venv/bin/activate
bash enterprise/rehearse.sh
python -m enterprise test enterprise.test_continuity
```

The first command supplies its own private directories and temporary PostgreSQL clusters. It stops the disposable source, rejects a restore from before a correction, then verifies two separate recovery targets. It reconciles the older target against a subsequent deletion and confirms the newer target already reflects it. During the nested check the verifier switches its own database connection to the newer cluster, reads both financial briefs, returns to the older cluster and verifies the same briefs and the actual socket. It then destroys both targets and checks the original source. No HTTP traffic, user writes or external service switches occur. The outer restore duration includes the inner drill. Neither duration is a contractual recovery time.

## Operator custody

Keep writers stopped. Use a trusted source and the same schema and PostgreSQL tools on both sides. A [PostgreSQL archive can execute source-controlled SQL during restore](https://www.postgresql.org/docs/current/app-pgrestore.html). Never use an outside archive to test this process.

For a new local rehearsal the following optional configuration selects three separate locations. Use a fresh trusted parent outside the checkout. Pre-create directories accessible only to the operating account.

```sh
root=$(mktemp -d)
export YAWN_ARCHIVES="$root/archives"
export YAWN_RECOVERY_KEYS="$root/keys"
export YAWN_CHECKPOINTS="$root/checkpoints"
mkdir -m 700 "$YAWN_ARCHIVES" "$YAWN_RECOVERY_KEYS" "$YAWN_CHECKPOINTS"
python -m enterprise.recovery snapshot
```

Keep the generated archive reference private. Preserve the environment and use `python -m enterprise.recovery verify REFERENCE` with that UUID. Without any overrides the existing local layout remains in use. With any override all three absolute private paths are mandatory. They must be disjoint from each other and application state. Changing paths does not migrate existing archives or keys. Keep retrieval, retention and eventual disposal under the approved operator procedure. The test command's split layout demonstrates configuration only. One operating account still controls every local location.

The checkpoint holds encrypted deletion receipt references and a digest covering workspace policy, owner identity, pilot metadata, current revisions, evidence and follow-up. The active SQLite deletion ledger stays in application state outside PostgreSQL. Verification needs both the checkpoint and that ledger. It rechecks both before returning. The checkpoint cannot substitute for a missing ledger. Never re-create or overwrite missing receipts to pass verification.

Take fresh snapshots after applying migration 0007. Earlier archive schemas and checkpoint digests are incompatible. Preserve the earlier release and its controls separately if an earlier recovery exercise is required. Never advance a checkpoint against a disputed or restored source.

## Stop conditions

The local gate requires archive start at or before checkpoint capture, both no later than local clock time and both within 900 seconds. The verifier checks the window before restoring, before inspection and again at completion. A newer checkpoint cannot make an old archive fresh. This strict synthetic threshold demonstrates a proposed recovery point objective. Old evidence needs investigation and separate authorization. Do not change the clock or waive the gate.

Stop on identity, ledger, permissions, age, scope or financial disagreement. Keep the systems offline, preserve redacted incident evidence and reconcile against trusted source records. The verifier cannot detect coordinated rollback of all local controls or guarantee custody during a host failure. Independent off-machine key administration, immutable receipt and checkpoint copies, external clocks, alert delivery and staffed approval remain outstanding. Before any real cutover, separately rehearse an authorized writer freeze, routing, managed identity reconciliation, read and write checks, drift detection and rollback of post-cutover writes.

## Local alert evaluation

`python -m enterprise.ops alerts` prints JSON and exits 1 if any signal is present. It reads the current and previous UTC hour buckets. Check `python -m enterprise.ops status` for up to 24 buckets. Neither command sends an alert externally.

| Signal | Operator response |
| --- | --- |
| purge_failed | Follow the deletion incident procedure. Never confirm erasure while receipts disagree. |
| server_error or failed | Investigate service and import failures. Preserve aggregate evidence and pause intake if needed. |
| slow_import | A queue delay, successful preview or held result exceeded 15 seconds. Check worker health and backlog. |
| counters_unavailable or no_recent_samples | Confirm telemetry and service availability independently. An idle system can produce the same signal. |

The pause flag is reported separately. An ordinary financial hold alone does not trigger an incident. A zero exit status only describes sampled activity. The evaluator does not schedule itself, test the worker heartbeat, or replace independent monitoring.
