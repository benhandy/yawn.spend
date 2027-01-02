# From local review to a first paying team

Run the commands in this guide from `yawn/`.

[Standalone public demonstration and shared account rehearsal](../site/demo-release.md) · Fictional data only.

**The [fictional demo](../site/static-decision.md) is public. The workspace remains local.** The app runs a real workflow against PostgreSQL. Its signup, mail, support, durability and network assumptions remain local. An offline preflight passing is no authorization to serve traffic.

[Commercial decision and release gates](launch-review.md) · [Controlled local staging](../operations/controlled-stage.md) · [Release and approval gates](../operations/stage-release.md) · [Updated operating budget](../operations/stage-economics.md)

## The fourteen launch decisions

1. **Publish today?** Only the approved static demo is live. Additional releases and any hosted analysis or login require separate approval.
2. **Free registration?** Locally, yes. Generate a fictional address and open the simulated message in the same browser, or use a specific .test address and the file mailbox. No public accounts.
3. **Actual software?** Yes. Create an empty workspace, correct and accept exports, inspect matched periods, download a brief, model agent demand and invite a reviewer.
4. **Bring a real bill?** No. Require independent review of access, recovery and data handling plus written approval of the purpose, jurisdiction, retention, support and deletion terms first.
5. **Multiple businesses?** Distinct memberships, PostgreSQL policies, serialised changes and concurrent processing are exercised locally. Shared internet traffic, availability and isolation in a managed database remain unproven.
6. **Provision what?** A domain, DNS, static edge, private application and worker, PostgreSQL, protected backup and deletion storage, key service, identity, mail and operations. Keep staging isolated. No purchases for this rehearsal.
7. **Provider?** Start with a static site, then a managed web and worker pair with managed PostgreSQL. Prefer DigitalOcean if the isolation and parser checks below pass. Compare Render and a VM below.
8. **Budget?** Model USD 62/month for separate synthetic staging and USD 137/month for ten active businesses, plus unquoted services and labour. Reprice before approval.
9. **Accounts?** Owner-controlled registrar, hosting organization, identity tenant, mail sender with domain authentication, secret store, separate backup principal, monitoring, incident channel and support inbox. Use distinct environments and MFA.
10. **Owner decisions?** Choose the launch audience, public name and region, vendor contracts, monthly ceiling, data categories and expiry, support owner, review budget and pilot partner. Approve each change in exposure separately.
11. **Technical risks?** Shared sessions, usage limits, worker leases and separate receipts have been exercised on one machine only. Hosted identity, isolation under pooling, resource limits, regional failure, replay after recovery and abuse controls require proof.
12. **Professional reviews?** Independent application and cloud security assessment, privacy and contract counsel, financial controller review on approved exports, assistive technology users and a recovery witness. Synthetic reviews cannot replace them.
13. **Fastest public path?** Approve a static fictional demonstration with a clearly unavailable account destination first. Verify anonymously in staging, including when the app is unavailable. Release only after sign-off.
14. **Fastest revenue path?** In parallel, recruit one design partner with repeat, comparable files. Rehearse two fictional cycles before allowing a bounded read-only export pilot. Agree scope, price, outcome and support in writing. Broad free signup can wait.

## Intended system

```text
Visitor ── HTTPS ── static edge (allowlisted public output only)
                       │ top-level link, no shared cookies
Member ── HTTPS ── app ingress ── Django WSGI ── verified identity + mail
                                     │
                       runtime role, TLS, workspace context
                                     │
                    PostgreSQL ── leased queue ── isolated parser worker
                         │                              │
                 encrypted backups             short-lived staging
                         └── restore checks against independent deletion receipts
```

Use the [data inventory, permission matrix and holds](../workspace/business.md), [runtime settings](../operations/runtime.md), [restore procedure](../operations/continuity.md) and [agent assumptions](../budget/agent-capacity.md) together. Keep the PostgreSQL queue and exact financial engine. A second message broker or permanent raw export bucket adds little value here. For hosting, separate the keys from the database and issue short-lived service credentials. Require an independently durable, access-restricted deletion log. Never recreate it from a potentially stale database.

| Approach | Web and queue | Durable state and isolation | Decision |
|---|---|---|---|
| [DigitalOcean App Platform](https://docs.digitalocean.com/products/app-platform/details/limits/) | Two processes, managed runtime | Ephemeral local storage. Externalize keys, rate counters, leases, mailbox and recovery ledger. Test sandbox and private networking. | Preferred after those changes. No host patching, familiar PostgreSQL and portable process boundaries. |
| [Render](https://render.com/pricing) | Separate web and worker | [Persistent disks](https://render.com/docs/disks) do not resolve shared recovery state. Verify region, isolation and parser support. | Alternative if regional or operational fit is better. Quote the whole stack including team fees. |
| [Linux VM](https://www.digitalocean.com/pricing/droplets) | One 4 GiB VM around $24/month before database and backups | Closest to sockets and local sandbox. Single failure domain and operator-owned patching, TLS and recovery. | Synthetic staging fallback if the managed runtime cannot confine parsing. Never expose the local launcher. |

Use a managed OIDC provider with verified addresses, stable issuer and subject mapping, MFA and tested logout before intake. Require invite-bound identity, reset throttling, sender verification and suppression handling. Local Django auth and identity fixtures demonstrate behavior only. Verify parser containment on target Linux and follow [OWASP upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html). Review [Django deployment checks](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/), including W005 and W021, before widening HSTS.

## Rehearsal and release control

From a clean checkout, install the pinned environment in [runtime](../operations/runtime.md). Run `bash enterprise/start.sh` for both previews or use the separate WSGI commands there. Never run them against the same ports concurrently. Run `bash enterprise/rehearse.sh` for a disposable restore. With a local Docker engine run `bash infrastructure/images.sh` to build the disconnected test image and export only public assets. Neither image serves production traffic.

[Example environment](../../yawn/infrastructure/preview.env.example) gives the complete offline settings. Use the three SITE/APP settings for `python -m public.build`. Release requires distinct bare HTTPS origins. Inspect only `reports/site`. The other hosted-check values are for `python -m enterprise.runtime preflight` with operator-mounted keys and a CA. Never reuse this profile to start the service. The runtime refuses that. See runtime.md for the worker port, credentials, permissions and failure behavior.

1. **Before staging** freeze source and immutable artifacts. Verify lock files, image provenance, migration plan, recovery copy and a separately backed-up receipt chain. Separate DNS, databases, IAM, backup keys, mail, logs and provider tenants. Keep staging synthetic. Do not copy production to staging.
2. **Staging acceptance** rehearse schema changes against a clone with a dedicated migrator. Run `python -m enterprise makemigrations --check --dry-run` locally. The disposable setup owns local migrations. Verify restricted runtime grants, deletion replay, worker readiness, two isolated businesses, exports and removal. Confirm redirects, host allowlist, TLS, cookies, CSRF, CSP, error responses and account recovery through the intended ingress.
3. **Approved release only** stop admission, drain work, snapshot, apply backward-compatible migrations once, start worker then web, test readiness, admit a small cohort, then switch static assets. Keep a previous compatible artifact. No production deploy workflow is enabled.
4. **Operations** page the named owner on stale readiness, missing receipts, backup failure, or unexplained tenant errors. Investigate queued age over 30 s for five minutes, p95 preview above 15 s, or more than 1% 5xx over 100 requests. Monitor volumes, spending and mail bounces. Record event type, duration and opaque IDs only. Exclude bodies, URLs containing tokens, filenames, addresses and charges. Deny support workspace access by default.
5. **Rollback** pause writes and jobs, isolate the affected release, preserve audit records and revoke sessions. Roll back compatible binaries and assets. For data recovery restore privately with the correct keys, replay later corrections and erasures or reject stale copies, verify membership and totals, then independently approve reopening. Never blindly reverse a migration. Measure recovery time and lost work in staging before promising any objective.

## Free usage and economics

This earlier preview-only sensitivity model is retained for comparison. Use the [current six-scenario model](../operations/stage-economics.md) for staging decisions.

Target the finance lead and IT owner of a software business reconciling two or more providers and a pooled agent allowance. Deliver a source-backed explanation and a checkable next-period decision. The agent estimate is a scenario, never evidence for why a charge increased. Let free users complete that entire loop. Consider paid collaboration, larger verified workloads and assisted close later. Defer provider write access, payment processing, automated savings claims and enterprise packaging.

Try two owned workspaces, two reviewer seats per workspace including pending invites, and 50 queued previews per workspace per UTC month. Set YAWN_FREE_WORKSPACES, YAWN_FREE_REVIEWERS and YAWN_FREE_IMPORTS respectively. Positive integers through 999999, unset by default. Retries with the same request ID do not spend another slot. Holds consume processing. Preserve reads, history and exports. The existing 1 MB file, 500 charges and 36 periods bound the workflow. Never evict history for an upgrade. Before opening signup also cap bytes per business, jobs per identity and concurrent parsers globally. Meter stored revisions and scenario churn. Alert before limits, especially during correction. Quotas alone cannot contain mass registration.

| Environment | Registered | Active | Expected peak sessions | Jobs/month | Light USD | Expected USD | Burst USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| Local | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Isolated test | 15 | 5 | 1 | 20 | 40 | 40 | 81 |
| Ten | 30 | 10 | 1 | 40 | 115 | 116 | 231 |
| Hundred | 300 | 100 | 2 | 400 | 156 | 156 | 312 |
| Thousand | 3,000 | 1,000 | 20 | 4,000 | 286 | 339 | 686 |
| Ten thousand | 30,000 | 10,000 | 200 | 40,000 | 1,145 | 1,375 | 2,827 |

Run `python infrastructure/cost.py` for the line items. Registered = three times monthly active. Light, expected and burst use 1, 4 and 16 previews per active account, simultaneous sessions rounded up from 0.5%, 2% and 8%, ten public views per preview at 5 MiB each. These are planning assumptions, not measured capacity. Burst doubles service budgets. Light halves compute at 1,000+ only. Add staging separately.

* [Compute and public traffic](https://docs.digitalocean.com/products/app-platform/details/pricing/) use $10, $25 and $50 web or worker units, then multiples. Model one separate static site, 1 GiB included and $0.02/GiB above that rounded up to whole dollars. Assume private traffic fits bundled transfer.
* [Managed PostgreSQL](https://docs.digitalocean.com/products/databases/postgresql/details/pricing/) starts at $15 for single-node testing. Budget $60 for two $30 nodes at small scale, then larger reserves, with seven-day point-in-time recovery. Confirm actual standby eligibility, plan, region and storage before relying on this. Extra database reserve assumes growth in history, indexes and job logs.
* [Private copies](https://docs.digitalocean.com/products/spaces/details/pricing/) start at $5 for 250 GiB and 1,024 GiB outbound. Budget more at scale for redundancy. Reserve $20–100 for mail and $10–150 for monitoring, both simulated at test scale. These are allowances, not quotes. Django authentication has zero incremental license cost. Add managed identity by actual active users, domain, DNS, key service, extended retention, additional regions, support, taxes, labour and professional reviews separately. No vendor accounts created.

## Launch gates

The table is a decision record. A passing local check cannot close a hosted gate.

| Area | Evidence now | Required next proof |
|---|---|---|
| Product quality | Two simulated reviews, 89.125/100 before follow-up fixes | Independent >95, every category ≥9 and no material financial error |
| Financial correctness | Exact controls, holds and recurring comparisons | Controller signs off on each approved format and every discrepancy |
| Website | Standalone demo, protected hero and loopback HTTPS | Zero loopback links, external form submissions or private assets on approved origin |
| Free signup | Browser-bound synthetic mailbox and quota tests | Verified delivery, expiry, recovery and abuse limits on staging |
| Authentication | Two-process session revocation and local recovery | Managed identity and MFA with verified removal across all instances |
| Onboarding | Empty → held → accepted → third bill | At least 8 of 10 consented teams complete unaided and return |
| Isolation | Membership checks, PostgreSQL and concurrent tests | No unintended reads or writes on real managed roles, including pooled connections |
| Data protection | Encrypted queued bytes, history controls, deletion receipts | Key rotation, expiry and erasure proven across copies and support tooling |
| Configuration | Refuses incomplete hosted settings | Zero unexplained deploy warnings and reviewed ingress policy |
| Architecture | Local WSGI and separate worker | Restart and horizontal scaling preserve revocation, jobs and deletion |
| Monitoring | Worker readiness and aggregate counters | Deliberate worker stoppage pages a named owner within five minutes |
| Recovery | Isolated restore, correction and deletion replay | Two witnessed restores within signed recovery objectives |
| Accessibility | Automated checks, focus, zoom and motion rehearsal | Keyboard, screen reader and physical phone completion with no blocking defects |
| Performance | Ten concurrent previews, local 15 s target | p95 under 15 s at planned peak and controlled overload in staging |
| Commercial | Unsent draft and two-cycle script | One partner confirms the next-period decision changed and agrees terms |
| Support | Local operating instructions | Staffed channel, incident drill and audited time-limited support |
| Legal and privacy | Data map, no customer intake | Counsel-approved notice, terms, processors, region and retention |
| Economics | Reproducible estimates | Measured cost per retained business plus budget alarms and spending ceiling |

### Promotion order and responsibilities

| Stage | Proven baseline | Engineering gate | Owner and external dependency | Monthly planning floor or budget |
|---|---|---|---|---|
| 1 Local demonstration | Fictional film, review and forecast | Refine with observed participants, quality target open | Authorize research | $0 incremental |
| 2 Production-like local | PostgreSQL, WSGI, offline checks and restore | Rehearse target networking, service credentials and distributed state | Select region and vendors | $0 incremental |
| 3 Hosted fictional demo | Static export only | Check CDN, rollback, DNS, TLS and account destination | Domain, static edge and publication approval | $0 within allowance plus domain and traffic |
| 4 Invite beta | Local reviewer flow only | Connect managed identity and mail, test containment and restore | Approve synthetic cohort, hosting and on-call | $62 staging plus private service budget |
| 5 Open free signup | Local enrollment modes and shared caps | Prove abuse controls, delivery and peak load | Terms, public intake approval and budget alerts | $137+ plus staging and identity |
| 6 Real-data pilot | Practice files only | Rehearse partner format, support and erasure | Controller, legal, security, partner permission | $137+ plus reviews and staff |
| 7 Paid pilot | Three-cycle synthetic rehearsal | Verify first review, return, handoff and exit | Signed offer, support and billing approval | $199+ plus operations |
| 8 Enterprise | Architectural groundwork | Independent assurance, regional failover, SSO and access reviews | Contracts, SLA, staffing and assurance budget | Custom quote, $2,195 scale model excludes assurance |

A private partner can move from stage 4 to 6 after satisfying all relevant safety gates without opening public registration. Do not advance by score alone. Account closure retains an address fingerprint to prevent immediate reuse. Treat it as pseudonymous data. Review retention of that marker, audit history, file mail and restored identities before promising erasure.

See [recurring operations](../operations/recurring-operations.md) for account scope, worker diagnostics, policy checks and rollback.
