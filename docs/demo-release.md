# Public demonstration and free-account rehearsal

**Release boundary** — Only the static fictional example is a candidate for a future public launch. No infrastructure, account service, tracking or mail sender is enabled. Do not use customer data. The [launch decision record](launch.md) covers approval gates and costs.

## Build the static candidate

From the repository root of a clean checkout with Python 3.13, run these commands. The reserved test origin is deliberately unsuitable for publication.

```sh
unset YAWN_APP_ORIGIN
export YAWN_SITE_PROFILE=demo YAWN_SITE_ORIGIN=https://demo.studio.test
python -m public.build
python -m public.archive
python -m public.serve
```

Open [the isolated preview](http://127.0.0.1:8772/). The preview verifies the built files before listening on loopback. Stop it with Ctrl+C. Unset both exported variables before starting the normal paired local previews. The demo refuses existing output. To rebuild, use a clean checkout or move the previous reports/demo and reports/demo.zip aside.

The archive contains the **contents** of reports/demo. Retain the printed SHA-256, origin and commit with the closed release record. Never upload the repository, the reports parent, private state or a release report. The two-origin release profile still builds linked pages for future application testing. Do not use it for a demo-only launch.

The protected first screen retains its original artwork and navigation. Its analysis action opens the fictional review. Workspace explains why registration is unavailable. The third bill spans 29 March through 25 April. Its separate brief is generated from the second and third exports. Never interpret the decline as savings, or mix it with the workload scenario.

### Rehearse without a provider

With the [browser prerequisites](home-film.md) and OpenSSL on PATH, run `python -m unittest public.test_build` and `python -m public.rehearse`. The latter starts a temporary HTTPS origin on 127.0.0.1. A Python client trusts only the generated test certificate. The isolated Playwright page permits that self-signed certificate and refuses requests outside its loopback origin. Run with DEMO_BROWSER=firefox or webkit using matching Playwright browser installations. This exercises paths, media ranges, accessibility, navigation and asset boundaries. It cannot establish real certificate validity or edge behavior.

### Before publication

1. The owner chooses a domain, operator, region, acceptable infrastructure costs, incident contact and privacy notice. Obtain approval for external testing and publication separately. Use a dedicated static origin with no workspace cookies or inherited scripts.
2. Rebuild with the approved bare HTTPS origin. The candidate targets [Cloudflare Pages paths and 404 behavior](https://developers.cloudflare.com/pages/configuration/serving-pages/) and its [static header file](https://developers.cloudflare.com/pages/configuration/headers/). If choosing another host, implement matching extensionless paths, true 404s, byte ranges and headers there. Keep scripts, styles, media and fonts on the same origin. Disable analytics, third-party injection, forms, functions and automatic publishing.
3. Verify CSP, no cookies, TLS chain and renewal, DNS, caching, no public directory listings, MIME types and GET/HEAD behavior on the approved host. Confirm 206 for a valid two-byte range and 416 out of bounds. Check playback, rotation, keyboard, screen reader and touch on real devices. Follow both hero links. Inspect the reviewer key in each brief and validate computed values with finance. Confirm that account paths and raw exports stay unavailable.
4. Keep the previous verified static artifact. If the wrong origin, cookie, tracking call, asset or claim appears, stop release, restore the prior complete version and recheck caches and all entry points. A new release never justifies changing hero references.

## Rehearse two private web processes

Use a separate shell with the [locked runtime prerequisites](runtime.md), Node, Playwright, Chromium and PostgreSQL tools. Run `bash enterprise/rehearse.sh shared`. This command archives committed code to a private temporary directory, initializes a fresh PostgreSQL cluster, separates deletion receipts, generates independent signing and queue keys, and starts two loopback WSGI processes and one worker. No fixture account is required. The browser registers a fictional owner across processes, confirms a billing import, checks the last available account place and revokes the other session. Both processes must withdraw readiness on loss of the worker or receipt file. The test removes its own processes and files.

The normal CLI and local preview retain their previous session lifetime and secret behavior. The shared exercise explicitly selects YAWN_RUNTIME=shared-test with YAWN_ENV=local. It uses Django [database sessions](https://docs.djangoproject.com/en/5.2/topics/http/sessions/) with one signing key across replicas. Use dedicated test state and the same settings across every process. Do not run both modes against one database. Never copy a test secret to a hosted system.

| Setting in the rehearsal | Purpose |
|---|---|
| YAWN_WEB_PORT | Distinct loopback port per web process. |
| YAWN_SECRET_KEY_FILE, YAWN_IMPORT_KEY_FILE | Private absolute file paths. Separate random signing key of at least 50 characters and Fernet key. Losing the latter makes queued uploads unreadable. Drain work before rotation. |
| YAWN_RECEIPTS_FILE | Preexisting private receipt ledger outside the application state directory. It must match the database lineage. The rehearsal moves it only in disposable state before any servers start. Never initialize a missing ledger on a populated cluster. |
| YAWN_ENROLLMENT | closed pauses new registration, invited requires a current invitation, open permits synthetic self-service. Changes require coordinated restarts. A verification link cannot confer workspace access. Joining is a separate membership check. |
| YAWN_FREE_ACCOUNTS | Active accounts across this cluster. Registration rechecks the last place inside the creation transaction. Existing login and recovery stay available when full. |
| YAWN_FREE_WORKSPACES, YAWN_FREE_REVIEWERS, YAWN_FREE_IMPORTS | Owned workspaces, reviewer places including reserved invitations, queued previews per workspace per UTC month. |
| YAWN_FREE_MB_PER_MINUTE | Shared sliding 60-second admission budget in decimal MB. An exact retried request returns the original job before this charge. The independent 1 MB file and financial checks still apply. |

The deployment rehearsal uses [PostgreSQL advisory locks](https://www.postgresql.org/docs/current/explicit-locking.html) to serialize registration and budget reservations. A dedicated unpooled worker connection holds a session lock. Readers check its presence and recent successful polling via [pg_locks](https://www.postgresql.org/docs/current/view-pg-locks.html) and activity timestamps. Test visibility with the chosen managed roles. The global 40/minute identity ceiling is rehearsal backpressure. A shared cap can starve other users. Real intake needs fair per-principal limits and upstream abuse prevention.

Migration 0009 adds a short-lived admission table with lane, database timestamp and unit count only. Requests clear aged entries in their own lane. No address, filename, account or business identifiers are stored. The table is excluded from recovery snapshots. Apply migrations once with the migration role before new processes start. Grant runtime SELECT, INSERT and DELETE only on this table. On rollback stop intake, drain workers, preserve keys and receipts and restore the previous compatible binaries. Keep the additive table until nothing uses it. Do not start the old local runtime against moved state. Run [the isolated recovery proof](continuity.md) before resuming intake.

**Remaining gates** — The shared exercise is one trusted machine with private Unix sockets, independent receipt files and local operations storage. It does not prove multi-host durability. An unavailable ledger blocks shared web requests. Loss of a worker withdraws readiness. A supervisor must restart failed processes and ingress must respect readiness. Validate keys, rotation, persistent receipt storage, operational counters, delivery, managed identity and MFA, private networking, parser confinement, alerts, retention and recovery on the selected infrastructure. Signup uses simulated mail and .test addresses only. Retired addresses retain a pseudonymous fingerprint. Hosted commands remain disabled. Require independent professional security and privacy review and explicit customer-data approval before taking a real file.
