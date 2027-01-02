# From a first bill to the next decision

Run the commands in this guide from `yawn/`.

[Online decision record, costs and release gates](../research/launch.md) · [WSGI rehearsal](../operations/runtime.md)
**Release decision · Local rehearsal with fictional data.** No customer intake, paid commitment, production access, message delivery or hosted service. Keep the original standalone tools available. The local enterprise preview requires extra dependencies.

## Clean start

Use a trusted non-root account on macOS arm64 or Linux x86-64 with Python 3.13, PostgreSQL server utilities on PATH, and on Linux libseccomp.so.2. From a fresh checkout with the two ports free, run the following once.

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: --require-hashes -r enterprise/requirements-3.13.lock -r enterprise/requirements.txt
bash enterprise/start.sh
```

Return with `.venv/bin/python` on PATH by running `. .venv/bin/activate && bash enterprise/start.sh`. The launch script preserves local data and ends old sessions. Ctrl+C stops the previews. Stop the database separately with `pg_ctl -D private/enterprise/db stop`. The public example is [on localhost](http://localhost:8770/) and the private [sign-in page](http://127.0.0.1:8771/login/) uses a different hostname. See [workspace setup](business.md) for generated local credentials. Do not send credentials or include private state in a report.

### Rehearse with a finance owner and reviewer

1. Choose **See an example** then **Explore the demo**. Expand South. Aster’s two four-week bills rise from USD 248,000 to 312,000. Row 50 accounts for 18,000 of South’s 78,000 increase. Check rates and usage before assigning a cause. [Reproduce all three Aster periods and the separate April capacity estimate](business.md). Use a different empty workspace for the Summit drill below.
2. Sign in as an owner of an empty fictional workspace. Choose **Pilot**, select the fictional feed and start. Use the generated owner and reviewer for the same empty business, or provision a local reviewer through Team. No message leaves the computer.
3. Grant permission for the first local Summit example. Verify USD 60.00, confirm scope and save. Sign out. Return through Pilot for USD 72.00. In another browser context, open the comparison as the reviewer. Cross-check Cedar +12.00 using row 3 of both bills.
4. As owner select **Plan follow-up**, Cedar and the usage question. Enter a fictional whole-bill threshold of 65. This sets an in-app observation only. Confirm the simulated handoff in Pilot. A draft subtotal uses two current reviews and an explicitly supplied test amount in the same currency. It is transient and excludes tax. Nothing is charged, sent or renewed automatically.
5. Simulate renewal with the fictional feed, then preview and save the third bill at USD 67.00. Open Follow-ups. Cedar fell by 6 and Moss offset 1. The total fell by 5 and remains above 65. Check supporting usage records before assigning a cause. Only the owner can record a status. No verified savings or reviewer approval is inferred.
6. Try the [longer period](../../yawn/evaluation/returning/longer.csv). The hold protects the accepted series. Confirm matching scope to inspect both full windows. A higher full total, USD 80, has a lower daily average, USD 20 versus approximately 22.333333. The worksheet does not trim days, project a month, annualize or save a new comparison. Missing internal dates remain held. The owner must check missing boundary days, account coverage and partial exports.
7. Try [multiple posting groups](groups.md) in a separate business. Do not mix the panels. If source evidence arrives after a hold expires, start a new check with the original disputed file. Never infer a posting count from the sum.
8. Check **Team → Exports and retention**. Block the reviewer’s downloads and retry an old URL. Re-enable if appropriate. Export the current records and confirm the original and follow-up references. End the simulation, cancel outstanding invitations, revoke reviewer access and review deletion. Follow the [governance guide](../operations/governance.md) for account closure. The owner must transfer ownership to a locally managed reviewer before closing their own account.

### Scope, pricing and history

A plan selects ordinary file intake or an optional, read-only fictional feed. The feed exposes only the next file in a fixed local sequence, with consent and an exact prior-history match. It reuses the queue, worker, parser, preview, confirmation and revision checks. It has no credential input, direct acceptance, live connection or scheduled refresh. A changed history stops the feed. Ordinary workspace access is independent of the rehearsal plan.

Current periods count once. Corrections do not create another unit. The decision stage binds two current revision IDs. Adding or replacing a reviewed bill retires the draft. Renewing requires two later bills before the next decision. Closing stops new feed requests. Existing previews retain their own expiry. Local activity records state transitions. This is a simulation of a simple two-review offer. There is no production invoice ledger, processor, metered settlement or tax engine.

A follow-up binds exactly one earlier revision to a later anchor. Each later bill is compared against that anchor. Missing providers remain unknown. A new status references a particular subsequent revision. Correcting a referenced bill invalidates its interpretation. Replacing the anchor removes its investigation. No original uploads or superseded financial rows are archived. Status updates retire stale work by advancing the workspace generation. The current portable record includes the follow-up. The standard brief remains a reproducible financial comparison.

### Repeat the checks

Install Playwright and axe at the versions in [CI](../../.github/workflows/offline.yml). Use full release checks in a fresh disposable clone with the previews stopped. The enterprise verification command creates synthetic accounts and data in that checkout. Each rehearsal script uses its own committed archive and disposable cluster.

```sh
bash scripts/verify.sh
bash scripts/verify_pilot.sh
bash enterprise/verify.sh
bash enterprise/rehearse.sh
bash enterprise/rehearse.sh cycles
bash enterprise/rehearse.sh duplicates
bash enterprise/rehearse.sh returning
```

Set CYCLE_OUTPUT to a fresh absolute private directory for each browser panel if captures are desired. Time from requesting an example to preview and from the second example through the reviewer match is machine time only. See [the sealed expectations](../../yawn/evaluation/returning/README.md), [the original scoring protocol](paid-pilot.md) and [assurance evidence](../operations/assurance.md).

## Before an upgrade

Stop both application and worker. Keep an independently recoverable backup and deletion receipts. Test on a disposable copy. Migration 0006 adds reviewer permissions, workspace-specific directory IDs and retention review dates. Existing reviewers keep prior download access. Migration 0007 adds JSON fields for follow-ups and pilot state, empty by default. No existing amounts are converted. The launcher applies pending migrations before serving. Review generated schema, row policies, role grants and sample lifecycle before restart.

For rollback, stop writers and retain the verified pre-change copy separately. Earlier code could disregard export restrictions, lose source decision context and omit follow-ups. Do not run it on updated customer data. Reversing migrations drops new state. Only reverse on a disposable copy with explicit disposition of that state. Test receipt replay and correct revision identity before considering restoration. See [recovery and alerts](../operations/continuity.md).
