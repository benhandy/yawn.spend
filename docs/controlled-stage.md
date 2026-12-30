# Controlled staging · operator guide

**Local rehearsal only.** Nobody has approved a deployment. All addresses are fictional and anyone on this computer can choose any fixture. The HTTP issuer simulates address verification. Do not load customer data, expose a port, share a publisher key or invite a real person.

For a disposable reviewer lifecycle test, follow the [identity rehearsal](identity-check.md). The default demo below has no directory API or password and counter challenge.

## Start here

On macOS Apple silicon or Linux x86-64, install Python 3.13 with venv, Node.js 24 with npm, Chromium system libraries and PostgreSQL client and server tools including pg_config, initdb and pg_dump. Use a non-root account. The launcher creates a separate cluster without a TCP listener. It never needs your usual database. The first run downloads locked Python wheels and pinned browser packages. From the repository root run

```sh
bash scripts/stage.sh
```

Wait for `stage_passed` on first demo creation. The browser script exercises outages during seeding. Once seeded, restarts use the existing state. Open the [homepage](http://127.0.0.1:8770/), follow Workspace and choose a path.

| Goal | Identity and action |
| --- | --- |
| Start empty | Create a free account as new@studio.test. Verify in the local issuer and name a business. No sample bill is inserted. |
| Investigate a warning | Sign in as owner@orbit.test. Open Orbit Research for the latest reported days, both projections, decision and revision history. |
| Check a statement | Same owner, Orbit Production. Follow the USD +2,400 unexplained link. The last day differs. The original source rows remain available. |
| Review evidence | Sign in as reviewer@orbit.test in a separate profile. Orbit Research is read-only. |
| Check isolation | Sign in as owner@other.test. Only Horizon Labs is available. |

Use `bash scripts/stage.sh run` on a fresh checkout for completely empty state. Ctrl+C stops the launcher. The default app port is 8771 with a separate issuer on localhost port 58813. Keep the issuer port stable. A different issuer is a different identity even with the same address. Use the same address again to rehearse recovery. This cannot reset a real account or prove mailbox ownership.

```sh
bash scripts/stage.sh verify
# The stage launcher has installed the locked dependencies here
.stage-tools/venv/bin/python -m infrastructure.tls_check
```

Verification uses its own state and ports 58812 and 58813. Stop the demo first, or set a distinct YAWN_ISSUER_PORT for the check if two database clusters can run. Set STAGE_CAPTURE to an absolute empty output directory to capture 26 private views at seven widths plus axe samples. A successful check removes its own private state. Failures preserve private/stage-check. Stop any surviving dedicated processes and move that directory aside securely before retrying. For a clean demo, stop it and move private/stage aside as a unit. Do not copy state into another cluster. After a hard supervisor exit inspect its children and private/stage/business/db with pg_ctl before restarting. Never remove a live PID file. Missing keys, ledger or lineage require offline recovery.

## Connect one account

Set the exact fictional account, USD or credits, UTC dates and budget. Under Schedule billing updates, enable automatic acceptance only for a publisher you control. Download the one-time key outside the checkout and restrict it to the local operator. Reload the budget. Each UTF-8 file has a final newline and at most 64 KiB. Supply one row for every complete UTC day from the first day in order. Use a private directory (0700) for this inbox only.

```text
date,scope,unit,amount
2025-01-01,Orbit / Production,USD,6000
```

Publish complete snapshots by atomic rename into the directory. Start at 1.csv, then 2.csv and so on. For a rotated key continue the sequence shown in the source panel. Keep the exporting process and this local relay running separately from the app.

```sh
bash scripts/stage.sh follow /absolute/export-directory < /secure/location/publisher.key
```

The relay polls every minute. It waits at gaps and while a review is open. It reads the last committed cursor after restart. An unavailable database or file can back off, then stop. Check the next file and storage before restarting the relay. For a one-off use `bash scripts/stage.sh publish daily.csv 1 < /secure/location/publisher.key`. Delivering identical bytes with the same sequence is idempotent. If a file was **held**, fix it and use a higher sequence. Never edit an already delivered snapshot. Receipt, storage health and complete financial coverage are different states.

- The workspace row serializes publication, acceptance, ownership and deletion. The worker rechecks the owner, source identity and budget. It cannot read another account's pending object. A single encrypted proposal uses the existing Fernet import key with an internal business, source, seat, sequence, receipt time and digest binding. A digest identifies bytes and cannot attest to the provider.
- The ledger keeps accepted decimal rows and provenance. Accepted and matching raw objects clear immediately. The first worker sweep after 48 hours clears unread or held objects including paused sources. An offline worker delays physical disposal. Normalized pending rows and the key verifier are owner-only under forced RLS. The issuer directory and authentication records are separate from tenant evidence.
- Stale or missing days retain prior evidence. Changes to prior dates require explicit review. Ordinary transient failures back off for 1, 2, 4 and 8 minutes, then quarantine. Verify the original import key and check the file before a manual retry. Never bypass a hold. A paused source suspends reads. A running relay waits through an authenticated pause and checks again on the next poll after resume. Rotation, disconnection or loss of owner access invalidates the old key and requires a new relay. Disconnect revokes the key and removes pending data. Neither action erases the exporter's own files.
- Native invoice, multipart, compressed and full-cost workflows remain available separately. The private relay accepts only complete daily CSV snapshots. Do not connect a live provider, use a browser upload token for a publisher, or give a remote customer the local runner or database credentials.

## What each person can do

| Access | Evidence | Changes | Delivery and administration |
| --- | --- | --- | --- |
| Owner | Selected workspace including holds | Save, review corrections, decide, archive and delete | Configure source, rotate key, manage preferences, invite, remove and transfer |
| Reviewer | Accepted records, status, original evidence | None | Download only where explicitly allowed. Cannot read the inbox payload, mailbox or key. |
| Other business or removed member | None for this workspace | None | A session alone grants nothing |
| Worker | Current scoped owner only | Validate and process queued items | One advisory lease, rechecks before capture |
| Support | No support session or customer access | None | Redacted local diagnostics only |

Django selects a live membership before setting transaction-local actor and business values. PostgreSQL forces tenant policies on scoped tables. Identity and membership directories are application-controlled. The runtime role is trusted to set those session variables, so RLS is defense in depth. There is no automatic support bypass or additional administrator role. The owner performs administration. Use a separate browser profile to test revocation. Ownership transfer destroys prior delivery preferences and disconnects the source.

## Warnings, receipts and erasure

The forecasting engine decides when to warn. The optional local mailbox links one pending exception per business to its original review. A newer warning supersedes an undelivered one. Closing, acknowledging, pausing or disabling the warning cancels pending work. The worker checks membership again, renders an email using reserved invalid addresses, then saves a bounded receipt and clears the pending flag in one transaction. Failure before commit cannot create another committed receipt. Retry after 1 and 2 minutes, then require an owner retry. The last 30 transitions remain locally. In the demo only, a private/stage/business/mail.paused marker simulates an unavailable sink. Remove it before retrying. No SMTP or delivery claim. A future remote adapter needs stable idempotency keys, destination revalidation and provider acknowledgement reconciliation.

Deleting billing data clears accepted history, jobs, sources, warnings and private receipts through the existing deletion protocol. It leaves team access and the activity trail. Account closure and revocation are separate. Exported files, screenshots and keys outside the app remain the operator's responsibility. The independently mounted deletion ledger fences service if missing, mismatched or pending. Archive restoration excludes sessions, jobs, invitations, inbox credentials, private objects, managed bindings and delivery receipts. A quarantined target disables users, removes reviewers, replays current deletions and compares surviving history to a separate checkpoint. It is never promoted. External key custody and ledger durability remain unproven.

See [release controls](stage-release.md), [cost assumptions](stage-economics.md) and [recurring operations](recurring-operations.md).
