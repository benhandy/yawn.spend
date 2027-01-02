# Run a private release rehearsal

**Decision** · Use fictional data on an isolated machine. The application cannot promote a restored database or serve a hosted configuration. No procedure below grants permission to connect a real directory or process customer files.

## Boundaries and responsibilities

```text
Local web client ─── one loopback Waitress service ─── bounded financial parser
                            │
          separate worker ──┴── runtime DB role ── PostgreSQL on a private socket
                │                      │
        aggregate counters      independent deletion ledger
                                       │
     stopped writers ── backup operator ├── archive directory (encrypted)
                                       ├── private key directory
                                       └── checkpoint directory
                                                    │
                        matching release and ledger ─┴─► disposable PostgreSQL
                                                         check, disable, discard
```

Use one trusted operator account and one private cluster. The controller owns the underlying supplier originals, financial scope and decisions. A separate reviewer checks the evidence. The operator can access all application state and must stay outside the approval chain. Database superusers and the migration owner are trusted. The isolated control and storage directories exercise logical separation on one host. They offer no protection against losing the host.

Use the [stage guide](controlled-stage.md) for the managed sign-in exercise, [governance](governance.md) for role removal and [runtime](runtime.md) for the separate local-account rehearsal. Keep the public tour, offline analyzer and live demo launcher outside this installation. Never point one service at another's socket, queue key, control directory or receipt file.

## Reproduce the complete upgrade exercise

Use a fresh, trusted Git checkout containing commit `0f7978bf4c41d596b10d9abacc03af240a43ff80` and the candidate. The command executes both commits. A shallow clone or source ZIP alone lacks that history. Use a non-root account on Apple silicon or x86-64 Linux with Python 3.13, Git, tar, Bash, the supported PostgreSQL server and client tools from one release and, on Linux, libseccomp.so.2. Use a clean shell without inherited deployment or database variables. Run from `yawn/`.

```sh
umask 077
export PATH="$(pg_config --bindir):$PATH"
postgres --version
pg_dump --version
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: --require-hashes \
  -r enterprise/requirements-3.13.lock -r enterprise/requirements.txt -r enterprise/runtime.lock
exercise=$(mktemp -d)
python -m enterprise.continuity --evidence-dir "$exercise/results"
```

The program starts fresh clusters with TCP disabled, chooses a loopback web port and discards its own temporary state. The output directory must be new. Keep even these aggregate reports private. Successful completion requires exit 0 and the final `cold` record. A failed run can have partial reports. If cleanup fails, inspect the dedicated temporary cluster before removing anything. Never remove a live PID file.

| Evidence | What must happen |
| --- | --- |
| source, previous | The previous release closes a review, records a correction and disputed finding, and verifies issued text and a deletion in quarantine. |
| rollback | An index-name conflict causes migration 0024 to fail atomically. The new runtime refuses to start. After removing only the deliberately injected index, the matching old code opens with its unchanged schema and verifies a separate backup. |
| upgrade | Retry preserves the content of all 16 compared tables, including the synthetic suspended identity, issued copies, access grants, cases and history. The test compares whole ordered rows in memory. It exports no identifiers or customer records. |
| duplicate, stopped | A repeated request creates one queued import. One claim ends before publication. Artificially advance only that fixture's queue age by 95 seconds and expire the lease. A missing worker blocks readiness and the queue shows a backlog. |
| outage, active, replayed | Stop this disposable PostgreSQL server while the web process remains live. Restart database, web and worker. One retry finishes. Repeating acceptance returns the original revision. The synthetic delay triggers a review, never a benchmark result. |
| generation | Snapshot while writers are stopped. Restore, reconcile, publish a fresh generation and verify it again in a separate process. |
| negative | Erase the extra accepted statement after backup. Require refusal for an obsolete checkpoint, an absent archive, a truncated copy and a simulated stale clock. Interrupt verification after replay and prove the target was discarded. |
| cold | Stop and move the disposable source out of reach. Restore into quarantine, replay erasure, repeat under a rotated key, reconcile and discard. Require six monthly revisions, three issues, one close event, both findings, zero surviving statement periods and no promotion. |

The three monthly issues and the additional statement use separate storage models. Zero surviving statement periods in this fixture means the authorized erasure worked. The exercise reports the combined duration of both cold restores including process startup, in addition to each restore's own timer. The stage flow separately exercises the issuer outage and role changes. [Acceptance contract](../research/year-acceptance.md).

## Check the operator view

With the appropriate web and worker processes running and the same environment in the operator shell, run `python -m enterprise.runtime overview`. A one-time JSON snapshot contains installation-wide aggregates only. Never publish this report at a tenant URL. Read the first action, investigate and repeat. Probes call only the configured loopback health endpoints. Managed staging additionally checks the local issuer discovery document. Identity reachability alone does not establish assurance or authorization.

| Result | Response |
| --- | --- |
| Exit 0 · clear | These checks completed without an outstanding action. Check the recorded time. This is no guarantee of backup integrity, deployment safety or uptime. |
| Exit 1 · stop or runtime refused | Keep traffic offline. Verify the socket and database before investigating grants, schema or lineage. Check issuer and service processes next. Refusal can have no overview payload if startup configuration itself is unavailable. |
| Exit 2 · review | Read recent health refusals, slow or failed imports, local storage, release support and backup indications. The verdict can remain under review after service recovery. |

Readiness probe failures have their own counter. Polling the installation does not simulate customer traffic. The operation report retains up to 24 UTC hourly buckets and alerts on the current and previous ones. The maximum duration is an observed peak. The counters can miss data when storage fails. The release calendar is a dated [PostgreSQL support reference](https://www.postgresql.org/support/versioning/), checked in December 2026. Verify both the major and exact patch level independently. PostgreSQL 14 has reached end of support. The 18.7 exercise used matching tools on a separate disposable installation.

If a worker disappears, pause intake with `python -m enterprise.ops pause` in that instance, restore a single worker, review expired claims before resubmitting and inspect unfinished jobs older than 60 seconds. Keep admissions paused when storage drops below 512 MiB or storage measurement fails. Resume only after capacity and prior accepted records are checked, with `python -m enterprise.ops resume`. An import pause does not stop all financial writers. Shut down web, worker and publishers before maintenance.

## Prepare and verify a backup generation

Use an empty dedicated checkout, a running private PostgreSQL cluster and stopped application writers. The following setup is only for a newly initialized **single-host** rehearsal. Do not move a ledger in any existing installation. Do not repeat initialization on the same cluster. Stage already has a separate receipt location and its own configuration.

```sh
umask 077
bash enterprise/local.sh setup
custody=$(mktemp -d)
mkdir "$custody/archives" "$custody/keys" "$custody/checkpoints" "$custody/ledger"
export YAWN_ARCHIVES="$custody/archives"
export YAWN_RECOVERY_KEYS="$custody/keys"
export YAWN_CHECKPOINTS="$custody/checkpoints"
export YAWN_RECEIPTS_FILE="$custody/ledger/receipts"
mv private/enterprise/deletions.sqlite3 "$YAWN_RECEIPTS_FILE"
python -m enterprise.runtime check
python -m enterprise.backup_set create --writers-stopped
generation=$(cat "$YAWN_CHECKPOINTS/latest-verified")
python -m enterprise.backup_set verify "$generation"
```

Require success at each step. Record the returned generation privately and compare it to the pointer before using it. Keep the four absolute paths and matching source revision under separate administrative custody. Every future process using this installation needs the same receipt path. Temporary directories are appropriate only for this exercise.

The command requires separate private directories and an external ledger. It checks for connected database clients, acquires a local generation lock, captures the financial and activity inventory and compares it again after restoring a newly encrypted backup. The snapshot reader stops at 64 MiB of custom-format output and waits at most 90 seconds for that stream. Memory also holds encrypted and verification copies. Capacity for larger retained histories is unverified. A failure before publication leaves the previous pointer intact. Quarantine all partial directories. Do not manually advance the pointer, splice generations or discard the prior key.

The operator must exclude writers for the whole interval. A point-in-time connection check cannot guarantee this. Only a new verification against the current independent ledger can establish that a generation passes now. A recently modified file proves nothing about its contents. A new deletion blocks a previous generation with an obsolete checkpoint. While the source remains authoritative, create and verify a fresh generation. The [cold recovery exercise](cold-recovery.md) also demonstrates deletion replay with a refreshed comparison record. Never synthesize receipts or amend records during loss of the authoritative source.

## Recovery decisions

1. Stop admissions, web, worker, scheduled imports and publishers. Preserve the current independent ledger, issued evidence and incident timeline. Restrict access to the operator and the responsible reviewer. Escalate outside the app under the organization's approved procedures.
2. Confirm archive provenance, matching approved code, database version, separate credentials and the current deletion ledger. [PostgreSQL restore executes source-controlled commands](https://www.postgresql.org/docs/current/app-pgrestore.html). Never test a third-party dump in this verifier.
3. Use a fresh matching checkout and the four private paths to verify a generation. After source loss, `python -m enterprise.backup_set verify "$generation"` works without the original socket directory. Check erasure, counts, snapshot age, audit matches and `promoted=false`. Never start web or worker against the target.
4. Rebuild grants, directory bindings, delegated access, credentials, publishers and outstanding imports from independently authorized records. Reconcile writes after backup and check unresolved investigations with finance. The tool does not perform cutover or return users to service.
5. Before any actual deployment require independent operational approval, backup custody outside the host, tested rollback, monitoring and a second release decision. Keep incident evidence access-controlled and establish cause before resuming.

For key rotation on a verified generation, select its three matching subdirectories under the archive, key and checkpoint parents. The archive reference is in the selected checkpoint directory's `verified` file. Follow [rotation](cold-recovery.md) with three new empty destinations and the original independent ledger. Do not confuse the generation name with the archive reference. Test both keys separately before retiring either.

Take a verified checkpoint before every upgrade and after a material correction or erasure. The test permits at most 900 seconds of age for the archive and checkpoint. A target plan requires independently held backups no older than 24 hours and a verified restore within one hour. This short-window verifier deliberately refuses older archives. Operations would need more frequent copies or a separately designed and tested recovery mechanism. There is no automatic scheduling, key service, point-in-time restore or service-level commitment. [PostgreSQL continuous archiving](https://www.postgresql.org/docs/current/continuous-archiving.html) requires a matching base backup and a complete retained log chain. A logical snapshot does not implement that design.

Set retention and legal hold with the responsible organization before any customer use. Include exports, receipts, archived access records, keys, financial copies and preserved incident logs. Erasure replay keeps restored active data consistent. It cannot remove pre-erasure copies in backup media. On decommission stop services, revoke identities, inventory exports, verify required erasures and approve disposal of every retained copy and corresponding key. Never delete evidence under hold. [NIST continuity guidance](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final) informs the repeated exercise and maintenance cycle. [OWASP logging guidance](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) informs exclusion of credentials and financial payloads.

## Release integrity

From a trusted Git checkout on the exact revision, generate evidence outside the repository.

```sh
release=$(mktemp -d)
python -m enterprise.release_manifest > "$release/manifest.json"
git -C .. archive --format=zip --prefix=yawn.spend/ --output="$release/source.zip" HEAD
python -m enterprise.release_manifest --check "$release/manifest.json" --verify-zip "$release/source.zip"
```

The inventory reads committed Git blobs only and records file paths, modes, sizes and SHA-256. It summarizes pinned Python wheels, offline builder packages and the separate identity verification packages where present. It ignores the working directory, installed packages, host tools, browser binaries, container layers and inline workflow tools. Source hashes cover tracked declarations for those tools. This is a scoped component inventory. It cannot certify a deployment, detect every secret in committed content or authenticate the source. Obtain the approved revision independently. Verify on a clean machine before upgrading.

Use supported version-matched tools. Stop writers, verify the earlier release and a recent backup, review changes to fields and permissions, migrate offline and apply reviewed grants. The runtime rejects an unrecognized enterprise migration even when no upgrade is pending. If a migration fails, keep the installation offline. Verify the committed migration boundary independently. Revert to earlier code only if the schema, records and deletion ledger still match it. Otherwise restore the correct release in quarantine and reconcile subsequent activity. The rehearsal's rollback proves one atomic index failure. It grants no general downgrade permission.

## Inspect several observations offline

In a provisioned private test runtime, write each overview into a **new** operator-owned file under a restrictive umask. Preserve its exit status. A stop or review result is itself useful evidence. Keep these snapshots in protected storage. Never include them in the public site or a tenant download.

```sh
umask 077
python -m enterprise.runtime overview > during.json
# After the separately authorized intervention, collect a second reading.
python -m enterprise.runtime overview > after.json
python -m enterprise.operator_report during.json after.json > operations.html
```

The viewer accepts one to 24 local overview files from this release and sorts them by UTC capture time. Open the HTML locally. Its navigation needs no network access. The viewer rejects inconsistent actions and malformed snapshots. Unknown input fields are never rendered. It cannot authenticate a file or attest that the environment is still in the observed state. Independent generation verification remains essential.
