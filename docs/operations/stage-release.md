# Private release controls

Run the commands in this guide from `yawn/`.

**Decision · hold internet access.** The release target is a synthetic invitation-only exercise with no public sign-up, customer data, provider credentials or outbound mail. Start with the [operator guide](controlled-stage.md). Budget and vendor alternatives are in [hosting economics](stage-economics.md).

## What runs where

| Boundary | Inputs and outputs | Failure behavior |
| --- | --- | --- |
| Public | Static allowlist and fictional Aster evidence. No Django or customer API dependency. | Can remain available with the private app offline. Never publish a localhost link. |
| Disposable demo and pilot | Existing local setup, fixtures and storage, separate from rehearsal | No identity or data reuse across runtimes |
| Local verification | Fresh stage-check cluster, browser-driven fault injection and independent controls | No verification against a populated demo. Failed state stays private for inspection. |
| Local rehearsal | Local environment and explicit stage-test mode, separate PostgreSQL cluster, WSGI web, OIDC fixture and single polling worker | The ledger guard refuses traffic on loss of lineage or pending erasure. Failed worker readiness returns 503. An exited child stops the supervised stack. |
| Hosted check | `YAWN_ENV=hosted-check python -m enterprise.runtime preflight` with private file references in infrastructure/preview.env.example | Validates Django deployment checks, HTTPS origin and TLS trust configuration offline. No hosted listener, credentials, live IdP, DNS or connection proof. |
| Staging and production plans | Separate immutable image and site manifests, secret namespaces, job roles and capacity | Both targets are inactive. Runtime rejects these environments. No default keys, automatic infrastructure changes or deployment job. |

### Review proposed process settings offline

Use the [pinned local interpreter](runtime.md) and synthetic material only. Run the first command for a complete rehearsal. It creates disposable files, exercises both target names and checks the refusal cases. The second command reviews one operator-supplied JSON file.

```sh
python -m unittest -v enterprise.runtime_verification.Configuration infrastructure.test_plan
python -m infrastructure.preflight staging /absolute/path/to/operator.json
```

Copy [the JSON example](../../yawn/infrastructure/operator.example) outside the checkout. Substitute absolute paths to four private synthetic secrets and a public CA file following the [mount rules](runtime.md#check-a-future-configuration-offline). Generate the import key with the existing `Fernet.generate_key()` helper. Keep directories under trusted control. The unmodified example deliberately points to absent mounts. A single offline reviewer can inspect all references. Never mount the combined file or migration password into a service.

| Refused check | What to correct |
| --- | --- |
| `process_fields` | Supply exactly the listed sections and strings. Remove duplicate keys, fixture flags, inline secrets, extra public build inputs and credentials outside their intended process. |
| `roles_and_destinations` | Match the public sign-in destination to the web origin. Keep web and worker settings identical and use one database and CA for the migration. Match the inactive plan’s `spend_staging_runtime` and `spend_staging_migrate` principals. The production target requires the corresponding `spend_production_*` names. |
| `credentials_and_trust` | Use distinct HTTPS site and app origins, a separate database DNS name, readable PEM trust and independent signing, import, runtime and migration values. Check the import key format and permissions. |
| `django_deployment` | Resolve all deployment findings other than the two documented HSTS decisions. |

Exit 1 reports the failed group without echoing input values. Exit 0 retains `hosting_enabled=false` and the HSTS warning IDs. This reviews only the supplied settings and files for **one** target. It cannot compare custody across environments, inspect actual service mounts or grants, prove issuer or receipt service behavior, validate a live certificate or establish network isolation. Keep these as independent approval gates.

### Build and activate only after separate approval

1. Run `bash infrastructure/images.sh` on the approved clean commit with Docker, Compose and the release toolchain. It builds a Python digest-pinned private check image with hash-locked wheels, tests it without a network, and emits a separate scratch static build from a tracked allowlist. `python -m infrastructure.plan staging sha256:<64-hex-image-ID> /path/to/static` binds the digest to a checksum per asset and lists outstanding controls. Repeat for production. CI prints manifest hashes. Its image IDs and test origins are rehearsal inputs. The compose file is an offline validation target. No signing or registry publication performed.
2. Before a hosted candidate, obtain data-residency and budget approval. Require separate accounts and secrets per environment, a private gateway with operator allowlist, VPC-only database and outbound restrictions. Confirm the selected region supports private routing using the [App Platform network instructions](https://docs.digitalocean.com/products/app-platform/how-to/enable-vpc/) and [specification](https://docs.digitalocean.com/products/app-platform/reference/app-spec/). Remove fixture routes and local backends from a serving image. Use a private registry digest, provenance signature and service identities. Verify provider-side plan and withdrawal route before any listener is allowed.
3. The host must supply separate secrets and non-overlapping paths. Never bake them into a build, command, log or manifest. Separate application signing, ingestion encryption, issuer credentials, DB runtime and migration passwords, archive encryption, checkpoint and append-only deletion ledger. Grant no key-management privileges to the web process. Replace local file emulation with a durable ledger service and keys with rotation and dual-read recovery before cutover. Repeat the [local rotation and deletion drill](cold-recovery.md) across those independent boundaries. Production secret injection and a real hosted WSGI entrypoint remain engineering gates.
4. Require the [Django deployment checks](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/), exact host and proxy trust, authenticated TLS to the origin, secure host-only sessions, CSRF, CSP, content limits before buffering, isolated parser and no request payloads in logs. Redirect only after confirming HTTPS termination and forward-header trust. Decide HSTS scope and preload separately. Verify redaction at proxy, host, tracing and database layers. Local diagnostics expose status only. A health response cannot prove recent provider data.
5. Before any public signup, use a service-issued HTTPS [OIDC code flow](https://openid.net/specs/openid-connect-core-1_0.html#CodeFlowAuth) with [PKCE and redirect controls](https://datatracker.ietf.org/doc/html/rfc9700#section-2.1). Pin exact issuer, approved keys, audience and callback. Validate signatures, times, state, nonce, verified address and mapped subject, then recheck current membership. The [local adapter](managed-identity.md) verifies fixture discovery with an active key and optional overlap. Require real issuer discovery and key rotation, revoked-session propagation, managed recovery, verified MFA policy, abuse controls and account retirement before a real adapter. The fixture cannot prove federation.
6. Use [PostgreSQL verify-full](https://www.postgresql.org/docs/current/libpq-ssl.html), a private DNS name, trusted CA, restricted source network and no plaintext fallback. Run migrations with a dedicated principal. Apply the least-privilege grant inventory to the new runtime role, check ownership and forced [row policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html), and run cross-business tests as the runtime role. The rehearsal uses workspace for migrations and reader_writer for runtime. Neither superuser nor BYPASSRLS may serve. A dedicated [session advisory lock](https://www.postgresql.org/docs/current/explicit-locking.html#ADVISORY-LOCKS) controls polling. Never put this connection through transaction pooling. Allow the host to replace an unhealthy worker. Do not scale job consumers independently without preserving claim and owner checks.
7. Use forward-compatible migrations with a snapshot and independent checkpoint before changing data. This release adds identity, inbox metadata, private objects and mailbox state (0016–0019). The automated check rolls a **new empty** database back to 0015, verifies that serving is blocked, then reapplies and regrants. A separate TLS exercise rolls back failed transactional DDL. Never reverse these migrations on a populated business database. Freeze writes, stop publishers, capture the current deletion ledger and access removals, restore in quarantine, reconcile, rotate keys and rebuild access from current grants. Roll back only to a compatible signed application or roll the schema forward. Require a fresh recovery decision before opening traffic.
8. Monitor loss of heartbeat, oldest queued age, failed validations, quarantine, reporting gaps, manual reversals and missed checks. Operator review is due within five minutes of failed readiness. Pause intake on loss of control, protect the prior result, isolate the tenant, restore verified dependencies and recheck pending work with current privileges. Accepted usage remains authoritative until a new review. Redact logs and retain incident times, affected control names and counts. No external paging was tested.

## Provider sequence

| Order | Candidate | Exact boundary and practical next test |
| --- | --- | --- |
| 1 | [Azure exports](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-improved-exports) and [AWS CUR](https://docs.aws.amazon.com/cur/latest/userguide/what-is-cur.html) | Automate customer-scheduled cost exports first. Stage manifest completeness, version and partition checks before processing. Preserve native original files and independent invoices. Validate actual supported columns and payer scope with approved pairs before claiming compatibility. |
| 2 | [OpenAI API organization costs](https://platform.openai.com/docs/api-reference/usage/costs) | Costs are distinct from raw usage. Exercise pagination, complete UTC buckets, organization permissions and corrections. Existing replay is offline. No live calls. |
| 3 | [Anthropic usage and cost](https://platform.claude.com/docs/en/build-with-claude/usage-cost-api) | Keep administration credentials and cost reports separate from usage counts. Verify tier and workspace coverage and missing-page holds. |
| 4 | [Google Cloud billing export](https://cloud.google.com/billing/docs/how-to/export-data-bigquery) | BigQuery export needs an approved customer dataset, scope, query-cost ceiling and late adjustments. No dataset access today. |
| Separate | [ChatGPT Business and Enterprise](https://help.openai.com/en/articles/9039756-billing-settings-in-chatgpt-vs-platform) | Subscription billing has its own administration surface. Do not infer ChatGPT bills from API organization costs, seats or analytics. Require an authorized billing statement and supporting evidence. |

## Approval sequence

| Approval still needed | Spend assumption | Acceptance evidence |
| --- | --- | --- |
| Choose region, provider, operator, private gateway and a spend ceiling. Authorize only after implementing the missing hosted adapters above. | Estimate USD 62/month for synthetic staging plus quoted custody and access controls | Verified network boundaries and no anonymous route, named test subjects, exact build identity |
| Authorize sandbox identity, backup custody and an isolated restore test | Confirm provider allowances and extra vault, gateway and recovery charges in advance | Real MFA, session removal, transfer and restored deletion evidence. No customer files or real mail. |
| Separately authorize publication, DNS and a controlled sender if wanted | Domain, traffic and mail charges need pricing | HTTPS and privacy review, no local credentials, verified rollback, delivery receipts and opt-out |
| Approve a representative export and invoice, handling terms and supervised pilot | USD 137/month modeled for ten active businesses plus staging, support and legal costs | Matched evidence, correction, invoice close and exit verified with permission. No claim of paid demand or time savings yet. |

Defer general registration, additional provider credentials, remote notifications, pricing and enterprise assurances until the preceding evidence exists. No synthetic score can authorize activation.
