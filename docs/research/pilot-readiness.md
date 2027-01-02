# Local pilot evidence and online beta gates

Run the commands in this guide from `yawn/`.

**Release boundary.** This is a fictional two-business exercise on a trusted Mac or Linux machine. It has no production hosting configuration, live provider, customer evidence, notifications, automatic actions or enforcement. Start with the [walkthrough](../workspace/pilot.md).

## Data flow

1. [The launcher](../../yawn/pilot/__main__.py) binds a development WSGI server to 127.0.0.1. Owner-only state lives in `private/pilot/` or a dedicated 0700 directory. The database holds Django identity records, password hashes, memberships, sessions, workspace metadata and accepted billing projections. The disposable local credentials file contains plaintext passwords and must stay private. Anyone with access to that file can assume either role. The local operator, browser, disk and other processes on this machine are trusted.
2. Django authentication, database sessions and CSRF protection wrap native forms. Session cookies are HTTP-only and SameSite Strict on local HTTP. Sessions expire after one hour or browser close, subject to browser session restoration. Restart signs everyone out. Host checks, a script-free content policy and no-store responses limit browser exposure. No analytics are configured. Request paths, file names, form fields and exceptions are excluded from application logs. Failures may emit a generic console notice. This is insufficient operational visibility for a service.
3. [Membership](../../yawn/pilot/store.py) assigns one business per user. Each operation derives that membership from the signed-in identity. Only owners may preview, save, replace or erase. Reviewers can read history, evidence, comparisons and briefs. There are no globally accessible billing files, job records, unscoped searches or public downloads. Revisions are selected within the business. A displayed comparison links to its exact revision IDs. Replacement makes that link stale.
4. [Intake](../../yawn/pilot/finance.py) runs synchronously in the request process. A 1.5 MB request cap allows multipart overhead. Uploaded data is read in memory. The server reuses the existing workbook reader, daily charge validator and period engine. No raw file, filename or arbitrary extra field is persisted. The preview page carries normalized evidence in a signed form for 15 minutes. The signature binds the session, user, business, operation and generation. Signing supplies integrity only. The browser can read the contents.
5. Saving stores only current accepted projections with dates, currency, format, row numbers, provider aliases, exact amounts, control status and revision metadata. These persist until replacement or deletion. Results and [briefs](../../yawn/pilot/report.py) are derived on demand. SQLite starts write transactions with IMMEDIATE locking. The server rechecks membership and the generation, then replaces the old row and advances the generation atomically. Identical current projections are idempotent. A reviewed delete advances the counter even if empty. Outstanding previews cannot commit past it. Previously downloaded or displayed data cannot be recalled.

## Reproduce the evidence

Install the [pilot requirements](../workspace/pilot.md#operator-setup) and [browser verification tools](../../.github/CONTRIBUTING.md#reproduce-the-release-checks). Both commands test **committed HEAD** in temporary archives. The pilot script starts its own test servers and destroys its temporary fixture. Set `SHOTS` only for synthetic captures.

```sh
. .venv/bin/activate
SHOTS="$PWD/reports/pilot" bash scripts/verify_pilot.sh
DEMO_PORT=18765 bash scripts/verify.sh
```

| Local run | Observed result |
| --- | --- |
| Pilot source `d59ae5d` on Python 3.13.2 | Migration check clean. All 31 Django and finance tests passed, including 200 shuffled pairs compared with independent Decimal sums. |
| Chromium, Playwright 1.62.1 | 1440, 390 and 320 px passed. Each covered both businesses, all four accounts, empty state, held disagreement, first save, process restart, duplicate, comparison in both upload orders across the two businesses, reload, evidence, redacted export, cross-business denial, sign-out and deletion. Small widths emulate touch. |
| Existing suite at `4ccbbda` | 984 Python tests, 28 Chromium suites, benchmark smoke tests, CLI golden comparisons, 12,000 settlement checks and 1,440 monthly replays passed. The original engine, tests, CLI, homepage, dashboard, demo and verification script remained unchanged through the pilot work. |
| Aster Studio | USD 522.00 → 602.00. South +100.00, North −15.00, Harbor −5.00. Omitting a printed total removes arithmetic verification. A disagreement of USD 0.01 blocks acceptance. |
| Birch Works | EUR 240.00 → 210.00. Slate −45.00, Willow +15.00. Earlier charges have no printed control. The comparison makes no realized-savings claim. |

## Independent reviews and changes

These are **simulated reviewer observations** using fictional exports. No real participant study, production security assessment, assistive-technology certification or live customer evaluation took place.

- **Finance.** A separate reviewer checked 30 additional synthetic pairs, including up to 500 rows, and 24 header permutations. Compact summary and adjustment names such as GrandTotal could count twice. The pilot now holds those common labels, including All vendors, and asks the owner to confirm charge roles and units. Unfamiliar labels and omissions can still mislead. The matched-day explanation now names the provider explicitly.
- **Data isolation.** A separate file-backed run exercised four logins. Concurrent distinct corrections returned one success and one conflict. A preview paused during deletion returned a conflict with zero saved rows. The reviewer found an old comparison could download newly corrected figures. Revision-bound links and a regression test now hold that download until reload.
- **First use.** Independent keyboard use at 320 px confirmed correction, cancellation, deletion and sign-out. Review exposed hidden discrepancy amounts and unclear replacement consequences. Both figures now appear on a mismatch. Replacement identifies the active revision and total. Oversized requests have a recovery link. The first saved period links directly to comparison on phones. Very long exact decimals can wrap across lines on a narrow display.

## Before any private online beta

Each row is an open gate. Require evidence from an explicitly approved environment before opening access.

| Area | What must be demonstrated |
| --- | --- |
| Website and deployment | Separate the public explanation and interactive fictional demo from the authenticated app on distinct origins with separate cookies, identities, assets and stores. Provide a production application server, domain, TLS, secure cookies, secrets management, restricted networking, signed releases, staging, rollback and a tested removal of all local credential provisioning. Never proxy the local launchers. |
| Identity and isolation | Managed SSO and MFA, invitation and offboarding, role review, session revocation and rate limits. Prove tenant filtering in database policy, objects, queues, logs, caches and every export. Exercise denial and revocation across businesses with an authorized independent review. |
| Processing | Move parsing out of web threads into isolated workers without network access. Enforce per-tenant quotas, wall time, CPU, memory, decompressed size and concurrency limits. Bind queued, running, held, failed, canceled and accepted jobs to tenant, revision and deletion generation. Retry only transient failures with bounded attempts and idempotency keys. Reauthorize before reading input, publishing output and retrying. Test cancellation and worker crashes. |
| Storage and lifecycle | Managed encrypted database, per-tenant file authorization and short-lived private object access if retaining files becomes necessary. Set deletion deadlines for previews, records, logs and backups. Verify purge receipts, key rotation, recovery time, recovery point and restore without reviving deleted data. Establish retention and privacy terms with the customer. |
| Operations | Redacted audit events for role changes, imports, downloads and deletion, restricted support access, monitoring of latency, holds and failures, incident response, dependency updates, load testing and recovery exercises. Assign accountable operators and document escalation. |
| Product evidence | Obtain consent for de-identified design-partner exports first. Measure time to first correct explanation, comparable-pair success, recovery after holds and second-period return. Independently seal a new panel covering unknown sheet titles, conflicting scope and signed payments. Require evidence for missing links. Keep the invoice balance withheld when evidence is insufficient. |

After repeat use, prioritize one requested read-only connector using this same validation boundary. Require explicit approval before accessing a provider or scheduling refreshes. Savings and rollout decisions need documented changes, comparable demand, setup costs, rollout coverage, rates and quality results. Treat provider enforcement as an independent product decision.
