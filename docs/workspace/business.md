# A repeatable AI bill review

Run the commands in this guide from `yawn/`.

[Start with five fictional bills](../demo.md) using `python3 ../demo.py`. The separate manual setup below starts with empty workspaces.

[Private beta decision, backup rehearsal and incident runbook](../research/private-beta.md) · Customer admission remains closed.

A finance owner can bring a series of daily provider exports, correct an error, trace the largest movement and hand a brief to a second reader. Start with the [acceptance contract, role matrix and independent scoring procedure](../../yawn/evaluation/README.md). All exercises use fiction. The team has no participant outcomes, assurance report or evidence of realized savings.

[Run the two-cycle rehearsal and check a brief](paid-pilot.md) · Synthetic controls, recovery scoring and decisions before a paid offer.

[Check a repeated charge and review access before exit](source-review.md) · Includes the source decision contract and migration 0005.
## Start on a trusted single-user machine

Use a non-root account, Python 3.13 and PostgreSQL server utilities on PATH. The local parser requires macOS with sandbox-exec or Linux with libseccomp.so.2. Use a supported PostgreSQL version for new installations. The initial Mac exercise used existing 14.16 in an isolated cluster. Do not point the launcher at a shared server.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: -r enterprise/requirements.txt
bash enterprise/start.sh
```

Open [the public site](http://localhost:8770/) and choose **See an example**, then **Explore the demo**. Expand South. Compare the Tuesday rows. Ask IT for usage and rates before assigning a cause. Use **Sign in** to enter [the separate workspace](http://127.0.0.1:8771/login/). Keep these hostnames distinct. Browser cookies span ports.

1. Read the generated `private/enterprise/credentials.json` on this machine only. Use owner@aster.test and open Aster Studio. A new business starts without charges. Use the sample links, or [the disputed CSV](../../yawn/examples/pilot/disputed.csv) first. The one-cent difference must stop the save.
2. Preview [February](../../yawn/examples/enterprise-v1/previous.csv), check the scope and save. Sign out, return and open the evidence. Add [March](../../yawn/examples/enterprise-v1/current.xlsx). Confirm only if both bills cover the same accounts, terms, filters and aliases. Expect USD 248,000 → 312,000. South rose 78,000. North and Harbor offset 14,000. Trace row 50, then download the brief.
3. In **Agent capacity**, choose **Try Aster Studio**. The [April scenario](../budget/agent-capacity.md) uses separate task evidence. Compare +50% with current pace and save the plan. Return to spending with the [third CSV](../../yawn/examples/enterprise-v1/next.csv). Expect USD 312,000 → 291,000. Select the first and third bills for 248,000 → 291,000. No savings or causation follow from these charges alone.
4. Download the selected brief. Verify the source row numbers while both periods are still current. Sign in as reviewer@aster.test to inspect the same evidence without editing it. To invite another reviewer, enter a new fictional .test address under Team. Sign out and register that address. Use the link in the matching local file in `private/enterprise/mail/` and accept the invitation on the workspace list.
5. Repeat as owner@birch.test with the Birch pair. Expect 240 → 210 EUR with the first amount reported only. Clear Aster after reviewing the name, number and dates. Check Birch remains intact.

Ctrl+C stops the previews. Stop the private cluster separately with `pg_ctl -D private/enterprise/db stop`. The same start command reuses it. Restart invalidates sessions and preview signatures. Keep credentials, mail, socket path and database private. Use a fresh checkout to rehearse from scratch. Do not reuse this state for hosting. The [SQLite pilot](pilot.md), local dashboard and CLI retain their original commands.

## Decisions and boundaries

**01 · Separate static site.** Run `python -m public.build` to assemble reports/site. The server serves only named files and never accepts an upload. Fictional exports feed the existing finance engine at build time. The artifact contains the review and alias-free brief. Sign-in is a link only. Production URLs, social metadata and a real enquiry channel require separate approval.

**02 · One business per workspace.** A Django user can hold multiple seats. A unique user/workspace pair and partial unique owner constraint prevent duplicate seats and competing owners. Creation and transfer are atomic. Owners administer invitations and have the only write role. Owners can block individual reviewer brief downloads. Directory reviewers start with exports blocked. Support has no application route. The selector stores a workspace ID in the server session. Billing requests re-read active membership, including after parsing. Financial writes lock the workspace, recheck the role and advance the generation. Transfer also advances it. Stale previews cannot overwrite or resurrect evidence. Same-name businesses have distinct numbers.

**03 · Evidence lives in PostgreSQL.** The workspace is the organization and the serialization boundary. Each Revision is both the current period and its normalized source evidence. It includes source format, dates, provider aliases, exact amounts, currency, charge and control row numbers and control state. Up to 36 comparable periods survive. The operator must preserve the separate deletion ledger across restores. Corrections replace the projection with a fresh ID. Analysis and briefs are regenerated on demand. The import queue holds temporary ciphertext in the same database. There is no result cache. A single-period URL identifies one revision. Comparison links bind the ordered IDs. ReviewTask exercises deferred reauthorization on selected revisions. The separate import worker uses PostgreSQL leases.

The dedicated local cluster uses a private temporary socket with trust authentication and no TCP listener. Anyone controlling the local account is trusted. The HTTP role reader_writer cannot own tables. workspace migrates and evaluator creates test databases. The [PostgreSQL policy](../../yawn/enterprise/migrations/0002_evidence_policy.py) forces transaction-local business and actor scope on revisions. Django enforces roles and scopes identity, team and event queries. Import jobs also have an owner-only business policy. Other tables do not have RLS. This design guards against missing evidence filters, not arbitrary SQL or a compromised server. See [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).

**04 · Local identity only.** Django stores usernames, fictional email, password hashes, sessions, last login and activation flags. Session cookies are host-only, HTTP-only and SameSite Strict. One hour or browser close, subject to browser restoration. Sign-out closes the current session. Password change invalidates others. Registration links last 15 minutes, reset links 30 minutes and invitations seven days. Recovery and registration for a typed address go to local files. **Generate a test address** instead creates a random .test identity with an in-browser message. Only that browser session can use its link. Creating the account consumes the link. Restarting invalidates all pending registration and recovery links. Operator access to those files grants account access. No standing cloud credentials. [Future profile and adapter tests](../../yawn/enterprise/boundaries.py) require explicit secrets, TLS and MFA-aware identity resolution. No hosted launcher, live federation, email delivery or MFA verification. Follow the [Django checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) before connecting any external service.

**Account and business deletion.** Account lets you change a fictional display name, download your profile and current roles, and sign out other sessions. Revocation re-encodes the confirmed password and [rotates the Django session hash](https://docs.djangoproject.com/en/5.2/topics/auth/default/#session-invalidation-on-password-change). Other sessions lose access on their next request. Close account after transferring or deleting any business you own. Closing removes your reviewer seats and invitations, clears the name and email fields, disables login and reserves the address with a deterministic fingerprint. This is pseudonymous. The user ID, dates and audit links remain. Operators must separately clean up mail, fixture credentials, storage remnants and backups.

**Team → Exports and retention** lets an owner download the billing records, erase billing data while retaining access, or delete the whole workspace. The last option also removes its name, invitations, seats and review schedule. A numbered workspace row and activity trail remain. Keep the deletion ledger with this database lineage. The offline rehearsal checks both kinds of deletion across restores. It disables recovered identities and never promotes a database. Historical snapshots can still contain old account details. An identity reconciliation and erasure process is required before any real restore.

## Data lifecycle and operations

| Data | Access and expiry |
|---|---|
| Original upload and filename | Owner request. 1.5 MB envelope, 1 MB file, 500 charges. No filename stored. Encrypted raw bytes are cleared on completion, cancellation or cleanup. |
| Import job | Owner only. Encrypted projection, opaque signed form reference, status and hold messages. 15 minutes from upload. A new session may resume eligible work through Recent imports. |
| Accepted rows and calculated results | Current members until replacement or reviewed deletion. Copies already viewed or downloaded remain outside recall. |
| Account, membership, invitation, activity | Operator and relevant account or owner. Accepted and cancelled invitations removed. Expired invitations, mail and identities need operator cleanup. Events retain actor, business, time and action including billing deletion. No bill values or filenames. |
| Sessions and logs | Old sessions cleared on startup. App suppresses paths and exception bodies. Local PostgreSQL errors suppressed. No monitored production telemetry. |

Deletion is logical. WAL, storage remnants and downloads require separate controls. Manual encrypted snapshots and isolated verification are available. No scheduled backup service runs. Before hosting, separate migration and runtime secrets, enforce edge rate limits and hosted worker isolation, instrument redacted failures and enforce retention for mail, sessions, logs and backups. Encrypt backups, restore to an isolated environment, replay deletion records before access and verify tenant counts and brief IDs. Agree recovery time and data-loss limits with owners. Rehearse with fiction before any real file. Never migrate local credentials, mail or pilot databases.

Run migrations via the launcher. For upgrades, take an isolated snapshot, migrate a copy first, check row policies and run the journey. Roll back application code only with a compatible schema. Stop traffic and restore a verified snapshot if schema reversal would remove evidence or disable a policy. Never serve a partially migrated schema.

## Release and next decisions

- Run the [original gates](../../.github/CONTRIBUTING.md), then `bash enterprise/verify.sh` on a clean disposable checkout with both ports free and the same Playwright and axe versions as CI. Stop its cluster afterwards. Public budgets are under 320,000 transferred bytes, under 0.1 layout shift and no horizontal overflow at 320, 390, 768, 1280, 1440 and 1920 CSS pixels. Require zero tagged axe violations on scanned states. Manual screen-reader, zoom, browser diversity and participant comprehension remain separate gates.
- Review [synthetic answer changes](../../yawn/evaluation/panel.json) independently. Require two identical imports in separate businesses, denied reviewer writes, concurrent replacement with exactly one winner, stale download denial, removal, restart and deletion. Any incorrect confirmation or cross-business visibility blocks release.
- **Phase 4.** Review the [local readiness evidence and open gates](../research/private-beta.md) before authorizing another environment. See the [Phase 3 handoff](../billing/recurring.md).
- **Before a paid pilot.** The project owner selects the partner profile, region, budget, retention terms, incident contact and hosting approver. Obtain explicit authorization for hosting, communications and customer data. Require managed authentication, support controls, monitoring, recovery exercises and an independent security review. Then measure first correct explanation and return usage over two cycles with consent. Defer provider connections, automated enforcement, pricing claims, estimated savings promotion and certifications.


The historical USD 522 → 602 → 570 series remains under `examples/pilot`. Its first two periods are also available at `/original.html` in the public build and `/practice/original/` in the private workspace. Use a separate fictional business for those five-day samples. The original films and build tools are preserved in commit `059e0a7`.
