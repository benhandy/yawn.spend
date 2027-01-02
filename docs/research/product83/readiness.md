# What runs and what still blocks hosting

Assessment against the local product and source on 24 December 2026. **Keep accounts, financial evidence and provider connections local and fictional.** No hosting target or supplier was provisioned. This inventory distinguishes working software from operational assurance.

## Capability map

| Surface | Available now | Boundary or gap |
| --- | --- | --- |
| [Homepage and walkthrough](../../home-film.md) | Protected interactive mark, silent captioned film, supporting pages, sample exports, guidance, trust and sign-in paths. | A static build can run independently. A sign-in link alone cannot provision an online account. Enquiries are drafts. |
| [Interactive browser review](../../workspace/interactive-review.md) | No-account fictional spend investigation, budget and task scenarios, source trail and brief. Offline file and local tour. | Demonstration only. No private billing intake, portfolio connection or live alert delivery. |
| [Team demo](../../demo.md) and [study copy](../../../yawn/research/README.md) | Disposable PostgreSQL and role switcher, owner and reviewer paths. Guided data or a separate prior-only rehearsal. | Anyone with local access can choose demo identities. Never ship the selector, practice feeds or study keys to the private service. |
| [Full local accounts](../../workspace/business.md) | Registration with local verification, sign-in, reset, change password, session invalidation, create or switch business, invitation, owner transfer, access removal, account closure. | Local mail and identities. Hosted delivery, identity provider, phishing-resistant MFA, SSO and directory lifecycle unproven. No entitlement to use real data. |
| [Owner intake](../../workspace/preflight.md) | Daily provider charges, bounded CSV or supported values-only worksheet, preview, asynchronous processing, hold and retry, explicit duplicate and correction handling. | Owner prepares the file and confirms scope. No general invoice reader, currency conversion or automatic inference of account, credit or payment roles. |
| [Review and report](../../billing/recurring.md) | Accepted periods, provider movement, matched observations, comparison history, investigation, text brief and [printable review](../../../yawn/enterprise/reviews.py) bound to selected revisions. A reviewer can check source evidence. | A matched movement does not establish causation. Verify common scope and reopen the current result before download. Issued copies stay outside application control. |
| [Budget monitor](../../budget/budget-monitor.md) | One current schedule per workspace. Named USD or credit account, daily evidence, cycle and recent pace, outlook, warning priority, owner note, history and text download. | One contract at a time. Separate from period comparisons. Complete-day data can be late. Neither a receipt nor a recorded action proves intervention. |
| Recurring ingestion and notices | A local worker can check an owner-published file while the browser is closed, hold changes to past days and surface workspace warnings. | The worker cannot make the supplier publish sooner. No live supplier credentials, provider shutoff, verified inbox delivery or guaranteed service response. |
| [Agent workload](../../budget/agent-capacity.md) | Dedicated credit pool, completed-task totals, UTC coverage check, volume scenarios, [25% heavier future tasks](../../../yawn/enterprise/agent_sensitivity.py), optional flat excess price and a shared saved plan. | A conditional estimate. Include retry costs in measured credits. Mixed models, token tariffs, parallel execution and shared pools need separate evidence. Do not add the scenario to an overlapping budget. |
| [Governance](../../operations/governance.md) | Owner controls writes, review access, download rights, retention reminders, activity and portable exports. Reviewer access is read-only. | Reminder dates are not automatic deletion deadlines. Deleting bills, closing a workspace and disabling a user are distinct operations. No independent audit opinion. |
| [Offline tools](../../workspace.md) | CLI forecasting and backtesting, local dashboard, evidence, ledgers, attribution and what-if tools. The [SQLite pilot](../../workspace/pilot.md) is separate. | Richer ledger and batch tools are not implicit features of the authenticated UI. Files and local histories do not migrate automatically. |
| Internal exercises | Study instrumentation, synthetic scenarios, pricing assumptions, validation tools and assumed economics. | Keep outside customer navigation and public artifacts. No actual savings, demand, pricing commitments or assurance can be inferred. |

## Three different questions

In the baseline owner browser, Aster's historical USD bills and the rolling Northstar production budget use different dates and scopes. In the Cedar reviewer browser, the compute monitor has an accepted result even though the period list is empty. A blank list must not imply a zero bill. Give each result its own source, cutoff and next action.

1. **What changed?** Follow normalized rows from comparable period revisions to the investigation and brief.
2. **Can this account stay within budget?** Follow complete UTC days, freshness, projected crossings and any owner response. A recently accepted replacement can invalidate yesterday's interpretation.
3. **How much work fits?** Follow a dedicated allowance, measured completed work and scenario assumptions. Reconcile overlaps before any separate financial decision.

## Service boundaries

The [Django application](../../../yawn/enterprise/urls.py) uses one workspace per business. Current membership, role, export permission and revision eligibility are server decisions. [PostgreSQL records](../../../yawn/enterprise/models.py) separate import jobs, accepted revisions, monitor state and events, agent plans and access changes. The worker processes bounded inputs. Ownership, membership and deletion changes must be respected by queued work as well as subsequent requests. See the [data flow and assurance limits](../../operations/assurance.md).

The [local runtime](../../operations/runtime.md) and [hosted preflight](../../../yawn/enterprise/hosted.py) are different. The latter checks configuration offline. It cannot start a hosted service. The identity and storage [contracts](../../../yawn/enterprise/boundaries.py) do not connect an external provider. Do not expose a development listener, test mailbox, shared demo identity or local trust-based database. Keep the static artifact on a separate origin and outside application sessions.

## Release gates in order

Each line is a separate hold. Passing a local rehearsal permits no external release. Hosting, genuine data, customer access, external delivery and commercial commitments require their own explicit approvals.

| Gate | Evidence still required before proceeding |
| --- | --- |
| Public demonstration | Approved origin, allowlisted artifact and no private routes. Verify DNS, HTTPS, security headers, cache invalidation, 404s, video ranges, social assets, keyboard and assistive technology on the target. Test rollback with the private service absent. |
| Hosted free accounts | Restrict first use to synthetic data. Choose hosted identity and real verification or recovery delivery. Verify revocation, invitation expiry, throttling, abuse quotas and tenant boundaries on target. Separate runtime and migration roles, private storage, managed secrets, signed release assets, safe worker limits and rollback. |
| Controlled private beta | Invite-only admission, member removal drills, operating owner, resource ceilings, monitoring, incident communication and support access rules. Prove backup and deletion replay, recovery time, key rotation and fail-closed queue restart on the selected stack. Keep data fictional. |
| Financial validation | Independently assess controls, approve minimum fields and lawful handling, custody, jurisdiction, retention and erasure. Confirm source scope, evidence delay, export ownership and who can receive notifications. Test revocation and erasure across copies and backups before real intake. |
| Paid pilot | Define supported formats and exclusions, service expectations, approval authority, pricing, contract, budget, acceptance evidence and exit plan. Require a successful repeat close, independent handoff and support rehearsal within the approved scope. |
| Enterprise availability | Demonstrate identity federation and provisioning where required, access certification, audit export retention, capacity, on-call response, regional recovery and change control. Independent assurance and legal review must cover the actual service. No certification claim. |

## Operational acceptance

- **Identity and traffic.** Rehearse verification and recovery without local shortcuts. Validate secure cookies, HTTPS, trusted hosts, cross-site request defences, secret rotation and deployment checks. Set account, upload, expansion and work limits at the edge and worker. Review [Django deployment checks](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/), [OWASP upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) and [NIST authentication guidance](https://pages.nist.gov/800-63-4/sp800-63b.html) as design references only.
- **Data and migrations.** Check the deployed runtime cannot bypass [row policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html). Rehearse the exact migration against a restored copy, compare counts and money by workspace, and exercise application rollback before destructive schema changes. Verify deletion records remain available independently of a [database recovery](https://www.postgresql.org/docs/current/continuous-archiving.html). Replay erasures, reset access and require source reconnection before reopening. See [recovery practice](../private-beta.md).
- **Operations.** Alert on stale source coverage, overdue checks, queue age, failed or delayed delivery, backup age, failed restores and quota pressure. Keep financial values and raw inputs out of operator notifications. Assign a responder and test acknowledgement, escalation, pause and recovery. A local outbox does not establish recipient delivery.

## Illustrative infrastructure cost

At listed DigitalOcean rates, two fixed 1 GiB shared [compute units](https://docs.digitalocean.com/products/app-platform/details/pricing/) at $10 each plus entry [managed PostgreSQL](https://docs.digitalocean.com/products/databases/postgresql/details/pricing/) at $15 is **$35 per month** for those components. Replacing the database with a $30 primary and $30 standby makes **$80 per month**. Database redundancy alone leaves single web and worker processes. These published components cover only compute and database. Capacity requirements remain untested.

Price domains, storage, independent recovery copies, identity, mail, monitoring, egress, support, operational labour, region and staging separately. Validate parser isolation, durable source storage, database permissions and restore compatibility before selecting any service. See [launch assumptions](../launch.md). External references above were checked 24 December 2026.
