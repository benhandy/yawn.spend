# Acceptance contract for a year of AI spend

Frozen before implementation against 0f7978b. The target is a finance team with an independent engineering reviewer, on one private installation with an operator. One workspace per organization. Monthly signoff is per supported billing scope in USD. No card data, payment authority, customer imports or live identity. Treat charges, labels, identifiers, timestamps, subjects and exports as sensitive. Test with synthetic accounts and public examples only.

A local pass covers these fixtures and this machine. Require every row in a gate before an unconditional pass. A single erroneous accepted amount, permission leak, silent replacement or unrecoverable decision vetoes every gate that relies on it. Report holds, refusals, timeouts and incomplete coverage separately. Never count a refusal as throughput.

| Gate | Consequence of failure | Implementation and required evidence | Threshold and environment |
|---|---|---|---|
| Local development | Regression in earlier release | Reproduce earlier suites or explain differences. Run PostgreSQL, offline, previous close scenario, upgrade, source and GitHub checks. | No failed applicable tests on the exact feature and merge. Local + GitHub. |
| Finance | Misstated charges | Independent calculations, original file checks, compare source, invoice, receipt, reports and exports. Challenge omissions, duplicate, correction, tax, credit and scope. | Zero unexplained control errors. Preserve every held difference and historical issue. Local. |
| Supplier | Mistaken issuer or missing accounts | Compare register, every part, invoice, scope and result with independent delivery authority. | One complete original matched supplier month per claimed provider. Public if available or externally authorized evidence required. |
| Workflow | Stale or unauthorized approval | Two distinct seats, 12 consecutive closes, correction and selective reissue. Reconstruct from archive. Exercise overdue and blocked work. | All twelve defensible, affected decisions identified, zero lost original bytes or double approvals. Local. |
| Identity | Former employee retains rights | Browser login, enforced assurance, deny inadequate proof, repeat provisioning, suspend mid-task, reject replay and demonstrate reallocation. | Next protected request denied. Local evidence plus real target IdP mapping, emergency recovery and offboarding for full pass. |
| Tenant | Disclosure | Independent workspaces, stale seat, export, history, operator and recovery boundary tests. | Zero cross-tenant disclosures. Record trusted roles and scope. Local. |
| Demo | Misleading or unusable experience | Real Chromium, Firefox, WebKit. Keyboard, 320–1440 px, zoom, empty and populated states, actual file downloads. | No known critical automated accessibility issue or blocked primary flow. Protected artwork unchanged. Local. |
| Isolated stage | Unsafe install or change | Disposable current schema, data-bearing prior upgrade, interrupted operation, rollback, worker outage, separated credentials. | Missing prerequisites refuse service. Restored financial copies match. Local. |
| Recovery | Erased records or revoked grants return | Quarantined restore, fail stale or damaged archive, key rotation, replay erasure, no auto-promotion, compare issued files. | Local under 900 s. Target backup age at most 24 hours, recovery within 1 hour from an independently held copy for full pass. |
| Pilot | Real records exposed | All prerequisite gates, designated operator and target, privacy, custody and retention review. | Written scope and complete independent proof. External. |
| Production | Unmanaged outage | Pilot plus monitored load, off-host secrets and backup, incident exercise, rollback, security and accessibility review. | All target evidence reviewed. External. |
| Availability | Unsafe distribution | Production plus support, purchase review, demonstrated usefulness, prior-URL withdrawal and explicit release authority. | Complete distribution proof and authorization. External. |

## Workload, measurements and scoring

Preserve the 100,000 row shared cap and 1,000,000 local target unless new evidence justifies a change. Measure 10k, 100k, 500k and 1M. Probe 5M and 10M safely. Aim for preview and save each within 120 s at 1M locally. Ten concurrent small submission exercises must meet 15 s p95. Reopening, final evidence page and issue each under two seconds on the local scale fixture. Record machine, byte limits, storage and memory. This sets no hosted service expectation.

Report product, financial, engineering, operations, deployment and external assurance separately. 1–3 unsafe or missing, 4–5 significant gaps, 6–7 repeatable in bounds, 8 strong evidence with material limits, 9 exceptional with narrow gaps, 10 independently demonstrated complete criteria including applicable external controls. Scores never override gates. AI reviews do not measure adoption.

Reference points include the [provider contract](../billing/financial-intake.md), [previous close gates](close-acceptance.md), [governance](../operations/governance.md), [recovery](../operations/close-operations.md), [withdrawal procedures](../browser-release.md), [FOCUS](https://focus.finops.org/focus-specification/), [SCIM](https://www.rfc-editor.org/rfc/rfc7644.html), [continuity](https://csrc.nist.gov/pubs/sp/800/34/r1/final) and [accessibility](https://www.w3.org/TR/WCAG22/).
