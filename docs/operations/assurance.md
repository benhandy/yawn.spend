# Enterprise buyer evidence and open controls

**Scope** · Local synthetic evaluation only. No certification, audit opinion, legal determination or customer service commitment. This record supplements the [earlier control assessment](../research/control-review.md). No customer should submit real data.

## Architecture and data flow

```mermaid
flowchart LR
    Visitor --> Static["Public allowlisted files"]
    Static -->|Sign-in link only| Browser
    Browser -->|Loopback session + CSRF| Django
    Django -->|Check current seat| Seats["Users and memberships"]
    Django -->|Owner upload or approved example| Jobs["Encrypted PostgreSQL job"]
    Jobs --> Worker
    Worker -->|Bounded pipe| Parser["Disposable child"]
    Parser -->|Hold or preview| Worker
    Worker --> Jobs
    Django -->|Owner confirmation| Evidence["Current revisions and follow-ups"]
    Evidence -->|Scoped read| Django
    Django -->|Authorized download| Browser
    Django --> Audit["Workspace activity"]
    Django -->|Erase| Receipts["Separate deletion ledger"]
    Evidence -->|Offline snapshot| Archive["Encrypted archive"]
    Archive --> Targets["Isolated restore targets"]
    Receipts -->|Reconcile before readback| Targets
```

The original CLI, offline dashboard and SQLite pilot remain separate. The business workspace uses Django and PostgreSQL, a private local socket and an application role without DDL ownership. Workspace is the business boundary. Membership joins one active identity to one role and optional download grant. Revision stores normalized evidence for one current period. Imported jobs belong to a specific owner seat and generation. The server scopes actual requests. There is no application support account.

| Data | Access, lifetime and disposition |
|---|---|
| Login identity, password hash, session, verification mail | Local test addresses only. The operator controls the machine. Session expiry and local credentials are described in [business setup](../workspace/business.md). Closure disables sign-in and retains the address and audit history. Local mail needs separate cleanup. |
| Source and temporary job | Owner-only. Encrypted raw payload during parsing, then a hold, preview or minimized source check. Hold messages can include values. Temporary unequal windows retain an encrypted normalized projection. Fifteen-minute expiry, cleanup on worker or owner access. No jobs in logical backup. |
| Evidence and investigations | Members can read. Owner writes. Current normalized charges, controls, aliases, row numbers, selected team, threshold, status and revision references. Replaced or purged logically. Earlier alias-free briefs and owner JSON downloads cannot be recalled. |
| Pilot and administration | Owner manages plan, round and decision references. Billing deletion resets the simulation and clears investigations. Separate access grants, reminders, identity and event records remain. Reminder settings never schedule erasure. |
| Activity, recovery and telemetry | Owner sees up to 50 recent events in the redacted export. Operators have local state access. Hourly aggregate counters cover up to 24 hours. No operational service exports them. Receipts, database remnants, checkpoints, backups and copies need an approved retention and destruction schedule. |

## Buyer questionnaire

| Question | Demonstrated controls | Required before customer use |
|---|---|---|
| Can employees sign in with corporate identity? | **Isolated exercise only.** [Two local issuers](identity-check.md) exercise the code flow, shared challenge verifier and scoped reviewer revocation. [Signed ID token test](../../yawn/enterprise/test_identity_fixture.py) uses a disposable RSA key, fixed issuer and audience, one-time nonce, expiry, a subject directory and MFA claim. [SCIM-style fixture](../../yawn/enterprise/governance.py) supplies reviewer lifecycle events. | Validate a real provider, key rotation, authorization flow, MFA policies, device lifecycle, sender authentication, ordered directory changes and revocation across instances. The local HTTP sign-in uses passwords. |
| How is access limited? | [Permission matrix](governance.md), scoped exports, role rechecks, active-seat tests, PostgreSQL policies for revisions and jobs. A local process allows 40 account POSTs per rolling minute across the machine. | Verify deployed roles, trusted proxy boundaries, distributed limits, independent isolation assessment, break-glass procedures and access review owners. A view-only seat can copy displayed data. |
| What leaves the environment? | No live provider or payment processor, external mail delivery, hosted analytics or external identity service in the runtime. Users can intentionally download files. GitHub stores source and synthetic CI data. Package registries and browser distribution hosts supply build dependencies. | Identify hosting, directory, mail, support, backup and monitoring vendors before approval. Document processing locations, transfers, contracts and incident contacts. No production subprocessor list has been approved. |
| How are errors handled? | [Independent controls](../../yawn/evaluation/README.md), explicit holds, signed previews, bounded workers, current revision checks, [grouped decisions](../workspace/groups.md), failed retries and scope confirmation. | Validate actual exports and currencies, dispute escalation, account coverage, language, assistive technology and expected volume. A printed control verifies arithmetic only. |
| What happens after an incident? | [Pause and incident runbook](../research/private-beta.md), aggregate [alert evaluation and restore practice](continuity.md), encrypted snapshots with source offline, deletion replay and read-only rollback. | Assign primary and alternate responders, independent custody and restore authority. Test off-machine freshness, actual routing and failback, alert delivery, expiry, communications and acceptable data loss. Never promote a rehearsal target. |
| Can a customer leave? | Record portability, separate membership removal, account disabling, deletion confirmations and recovery receipts. An owner cannot close an account while owning workspaces. | Approve legal holds, actual erasure deadlines, archive disposition, identity deletion and evidence of completion. Audit snapshots are bounded excerpts. |

### Reference standards and implementation limits

The fixture follows a restricted [OpenID Connect ID token profile](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation) and [authentication method vocabulary](https://www.rfc-editor.org/rfc/rfc8176.html). The verifier uses the [PyJWT decoding API](https://pyjwt.readthedocs.io/en/stable/api.html) with an explicit algorithm. A provider assertion cannot demonstrate that a human completed MFA here. The [SCIM User schema](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1) informs the offline directory subset. The [identity rehearsal](identity-check.md) adds loopback-only SCIM Users operations and a second local issuer. Review [Django account management](https://docs.djangoproject.com/en/5.2/topics/auth/default/), [transaction locking](https://docs.djangoproject.com/en/5.2/ref/models/querysets/#select-for-update) and [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) with the deployment operator. Other tables depend on application scoping. The database administrator and local machine owner are trusted.

### Dependencies and operating targets

The versioned [runtime list](../../yawn/enterprise/requirements.txt) and [wheel hashes](../../yawn/enterprise/requirements-3.13.lock) cover Django, asgiref, sqlparse, psycopg including its binary package, cryptography, cffi, pycparser, psutil and PyJWT. PostgreSQL, Python, OS sandbox facilities and fonts are system or bundled assets. [Verification workflow](../../.github/workflows/offline.yml) records Node, Playwright, axe, Chromium installation and pypdf. [Standalone pilot](../../yawn/pilot/requirements.txt) has a separate dependency set. Before hosting, inventory base images, transitive system packages, locales and licenses, assign patch ownership and test upgrades against all controls.

Use local rehearsal thresholds of 15 seconds for ten concurrent queued previews at p95, 900 seconds maximum archive and checkpoint age at validation, and four hours as a restore exercise ceiling. No hosted availability or recovery objectives have been demonstrated. Stop on a confirmed exposure or unsupported claim. Keep all synthetic outcomes separate from human research.

### Commercial launch decision

1. Start with small finance-led businesses using daily pseudonymized AI provider charges and stable account scope. Require one finance owner, IT or procurement counterpart, independent reviewer and purchase decision-maker. Businesses with month-length changes need the temporary worksheet or genuinely equal windows. An incomplete ledger cannot support conclusions.
2. Close the technical and human assurance gates above. Obtain explicit authorization for hosting, research consent, outreach, pricing and real data. Agree support hours, currency, fees, invoice terms, liability, withdrawal, retention and exit before enrolment.
3. Observe three to five businesses through two real billing cycles. Use [the observation protocol](../workspace/paid-pilot.md). Preserve nonreturns, assistance, unresolved holds and disagreement. Aim for at least 80% correct eligible reviews without engineering help, a median within ten minutes, three genuine returns, two paid continuations and zero trust incidents.
4. Decide expansion from actual evidence. Defer live connectors, delegated administration beyond the two current roles, unattended deletion, automatic charging and spend enforcement until requirements and approvals exist. Do not extrapolate commercial demand from a software rehearsal.
