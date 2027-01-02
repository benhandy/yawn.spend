# Hosting decision and cost envelope

Run the commands in this guide from `yawn/`.

Use a single-region DigitalOcean App Platform project with a private managed PostgreSQL endpoint as the first option to validate. Keep the public static build independent. Run the private Django web and worker from one immutable image with separate process roles. Require a gated ingress, originate OIDC through managed login and admit only named testers. Private [VPC connectivity](https://docs.digitalocean.com/products/app-platform/how-to/enable-vpc/) addresses outbound database routing. It does **not** protect inbound HTTP. Confirm a supported same-datacenter pairing, approved residency, database trusted sources, region-specific egress and private gateway controls before provisioning. Keep the database off the public path. Require direct session semantics for the worker lock.

| Option | Why consider it | Trade-off and decision |
| --- | --- | --- |
| [DigitalOcean App Platform](https://docs.digitalocean.com/products/app-platform/details/pricing/) + [managed PostgreSQL](https://docs.digitalocean.com/products/databases/postgresql/details/pricing/) | Separate fixed-price worker and web, VPC and a small database starting tier. The [restore process](https://docs.digitalocean.com/products/databases/postgresql/how-to/restore-from-backups/) describes daily backups with seven days of retention. | First trial if private ingress, mount or secret injection, approved region, restore and gateway restrictions are demonstrated. Single node is disposable only. |
| [Render](https://render.com/pricing) | Managed web, workers and PostgreSQL keep the application portable. | Compare regional availability, backup window, plan dependencies and private access before switching. A viable second trial if gateway constraints block the first. |
| [Droplet](https://www.digitalocean.com/pricing/droplets) + managed database | Greater network and file-mount control. | Operator owns hardening, process supervision, certificate rotation, patching and failover. Keep as fallback for network constraints. |

Prefer managed, directly authenticated identities for the first trial. [Cognito](https://aws.amazon.com/cognito/pricing/) supports [authorization code with PKCE](https://docs.aws.amazon.com/cognito/latest/developerguide/authorization-endpoint.html). Enterprise federation and advanced threat protection change costs. Choose an enterprise tenant's existing issuer later only after checking issuer, identity lifecycle, MFA semantics, regional processing and group revocation. Never equate a verified address with an active organization membership.

## Monthly USD, modeled only

The [launch review](../research/launch-review.md) adds standalone website and interactive demonstration scenarios. Each models $0 incremental static delivery on the same site, subject to current plan limits and excluding the domain. Review the linked rate sheets before any purchase. The private estimates below use the same published anchors as the prior rehearsal. No paid service has been tested.

Run `python -m infrastructure.economics` for every line item. Excludes engineering time, taxes, support contracts, identity messaging fees, data migration, domain, legal and assurance work. No measured hosted consumption or charges. These are scenarios to budget a trial, with unpriced controls still capable of changing the total.

| Environment | Businesses | Web + worker | Primary + storage | Redundancy | Archive | Logs + monitoring | Edge/security | Identity + mail | Transfer | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Private development | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Synthetic staging | 2 | 20 | 16 | 0 | 5 | 10 | 10 | 0 | 1 | 62 |
| Pilot | 10 | 22 | 31 | 42 | 5 | 20 | 15 | 1 | 1 | 137 |
| Limited | 100 | 50 | 32 | 55 | 5 | 35 | 30 | 1 | 1 | 209 |
| Growth | 1,000 | 100 | 74 | 110 | 10 | 80 | 65 | 3 | 10 | 452 |
| Scale | 10,000 | 400 | 375 | 440 | 50 | 300 | 200 | 330 | 100 | 2,195 |

- Use the linked price sheets as anchors. Staging assumes two fixed 1 GiB components at $10 each, one $15 database, and the $5 [Spaces](https://docs.digitalocean.com/products/spaces/details/pricing/) base. The $40 service subtotal excludes resilience and access reserves. Private storage for queued files is in PostgreSQL. Retain separate encrypted recovery archives. Budget 64 MiB incremental DB space per business at $0.215/GiB even where bundled. Additional object storage above 250 GiB is listed at $0.02/GiB. Confirm separate key custody and immutable storage pricing.
- Assume three direct monthly active identities, two daily snapshots and 30 attachment-free messages per active business per month. Apply $0.015 per identity above 10,000 under the assumed Essentials allowance and [SES outbound](https://aws.amazon.com/ses/pricing/) at $0.10 per thousand, rounded up by category. No staging mail. Model 0.5 GiB outbound per business at a conservative $0.02/GiB reserve ignoring included transfer. No provider usage charges assumed.
- Larger machines, redundant web and standby database, archive growth, security, logging, monitoring and network reserves are planning allowances. They are neither SKU quotes nor verified load capacity. An isolated gateway, independent ledger, secrets manager, log retention and cross-region copies need priced approval. Do not budget the scale row as an upper bound. The single worker still scans owners. Benchmark at 100 businesses before indexing due work and partitioning by tenant.
- First free cohort proposal per owner is three workspaces, three reviewers per workspace, 50 ordinary queued previews per workspace per UTC month and 5 MiB per minute under the shared upload limit. Trial cap is 10 accounts. The local issuer has four test subjects. Tune from queue lag, archive growth, blocked registrations, delivery latency and high-percentile import cost. Do not sell an unlimited tier.
