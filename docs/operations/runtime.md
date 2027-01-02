# Private runtime rehearsal

[Upgrade from a populated release, inspect operator signals and verify separate backup generations](year-operations.md)

[Standalone public demonstration and shared account rehearsal](../site/demo-release.md) · Fictional data only.

Run this in a **fresh disposable checkout with fictional data** on a trusted, single-user machine. The rehearsal starts a Django WSGI process and a separate import worker. Both use the local PostgreSQL cluster, filesystem and deletion ledger. There is no cloud account, reverse proxy, tunnel, external email or hosted launcher.

## Start with an empty business directory

Use Python 3.13 on macOS arm64 or Linux x86-64, PostgreSQL server tools on PATH and a non-root user. Linux also needs libseccomp.so.2 for the parser. From `yawn/` run

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: --require-hashes \
  -r enterprise/requirements-3.13.lock -r enterprise/requirements.txt -r enterprise/runtime.lock
bash enterprise/local.sh setup
bash enterprise/runtime-smoke.sh
```

The setup command starts PostgreSQL on a private Unix socket and applies migrations. The smoke test uses an ephemeral loopback port and starts and stops its own processes. It checks the login page, missing, stalled, recovered and stopped workers, file-based configuration and refusal to launch in hosted-check mode. It uses a public CA certificate from the machine's trust store and generates temporary random secrets.

In two terminals with the virtual environment active, run one command per terminal.

```sh
python -m enterprise.runtime worker
python -m enterprise.runtime web
```

Open [local sign-in](http://127.0.0.1:8771/login/) and create a fictional account. Both processes default to port 8771 for identifying the worker lease. Set the same `YAWN_WEB_PORT` in both terminals to change it (1024–65535). Only the web process listens. Use one pair per checkout. Loopback cookies can be shared across ports, so use separate browser profiles for different rehearsals.

This command path never provisions fixture accounts. It preserves any existing directory and data in the checkout. Restarting the web process expires sessions. The standard [fictional example launcher](../workspace/enterprise-release.md) remains available separately. Do not run both against the same cluster.

## Operate and recover

- `python -m enterprise.runtime check` checks Django, migration state and the deletion ledger before starting either service. The runtime role has read access to migration history. Only the setup path applies migrations.
- `GET /health/live/` confirms HTTP service. `GET /health/ready/` also checks PostgreSQL against the deletion ledger and requires a worker lock with a successful queue poll in the last 30 seconds. A stuck or dead worker gives 503. A slow batch can also trip the threshold. The probes expose status alone. Readiness does not block direct local requests or override an operator pause.
- [Waitress](https://docs.pylonsproject.org/projects/waitress/en/stable/arguments.html) binds only to 127.0.0.1. Four threads serve up to 32 connections with a 30-second idle timeout and 16 KiB request headers. The transport bounds the body and keeps accepted uploads in memory through Django's 1,500,000-byte envelope limit. These limits are initial rehearsal settings. Measure queue lag, concurrent uploads and memory before selecting any hosting tier.
- Structured startup events report component failures by exception class. The server log handler discards raw request paths and exception text. Inspect aggregate counters with `python -m enterprise.ops status`. A refused startup requires checking the pinned environment, port, database setup and lineage. Never recreate a missing ledger to force readiness.
- Stop both processes with Ctrl+C, then `pg_ctl -D private/enterprise/db stop`. For an upgrade, stop writers, protect the prior database, queue key and independent deletion receipts, rehearse migrations on a copy, run smoke checks and confirm import, comparison and deletion before reopening. On failure keep writers stopped. Use the previous compatible code and verified snapshot with the [deletion replay procedure](continuity.md). Never downgrade a changed schema in place.

## Check a future configuration offline

The following template is intentionally incomplete. Use synthetic fixtures only. Provide absolute paths to mounted files outside the checkout. Keep each secret on one line, private to the owner (mode 0400 or 0600), independent and randomly generated. For this synthetic profile use at least 32 characters for each database password and 50 for the Django key. Length checks cannot establish randomness. Use regular files in trusted, stable mount directories. The check rejects final symlinks, hard-linked secrets, non-owner secret access and group or world writable trust anchors. The CA bundle must contain a readable PEM trust anchor and no private key. It may be readable by other users. The command checks file contents and permissions on the same open descriptor. It cannot guard a later mount replacement or inspect host ACLs.

Run from a clean environment. Remove local rehearsal flags, inline credentials, Django settings overrides, `DATABASE_URL` and inherited `PG*` or `SPEND_*` variables. Only the documented settings in [the example](../../yawn/infrastructure/preview.env.example) are accepted in the `YAWN_` namespace. The optional free limits in that file apply to local rehearsal only.

```sh
YAWN_ENV=hosted-check \
YAWN_APP_ORIGIN=https://app.example.test \
YAWN_DB_HOST=db.example.test \
YAWN_DB_NAME=spend \
YAWN_DB_USER=spend_runtime \
YAWN_DB_PASSWORD_FILE=/run/secrets/database-password \
YAWN_SECRET_KEY_FILE=/run/secrets/django-key \
YAWN_DB_CA_FILE=/run/trust/database-ca.pem \
python -m enterprise.runtime preflight
```

The profile expects a single HTTPS origin with a lowercase DNS name and no path or explicit port, a database DNS name and a dedicated role. It enables secure cookies, host validation, HTTPS redirection and a one-hour HSTS policy. The [Django deployment checks](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) run through the same registry as `check --deploy`. Two warnings remain visible. W005 covers all subdomains and W021 covers preloading. Both need a domain coverage review before enabling them. Other findings fail the command.

The [PostgreSQL TLS profile](https://www.postgresql.org/docs/current/libpq-ssl.html) requests `verify-full`. Offline checks parse the trust anchor. They cannot establish certificate validity against a live host, confirm database grants, test DNS, or verify a deployment. Authentication backends are empty and mail is disabled. Web and worker commands refuse this environment. Keep real secrets out of source, logs, evidence and rehearsal directories.

For a review that also compares the static destination, web, worker and migration profiles against the inactive target, run the [operator preflight](stage-release.md#review-proposed-process-settings-offline). It adds a separate check for the import key and migration principal.

Before hosting, replace local identity, mailbox, filesystem keys, process-local limits, worker lease and recovery storage with independently verified services or equivalents. Validate ingress, TLS, private networking, separate runtime and migration grants, key rotation, audited support access, durable recovery and redacted alerting. Require independent security and privacy review before customer intake.
