# Can a reviewer leave during a close?

The answer is testable on one trusted computer. A departed reviewer loses access at the next protected request. A replacement can finish the check without erasing the original finding. The owner can stop directory changes separately. This exercise uses fictional users and disposable keys. Keep all hosted modes disabled.

## Run independently

Use the [controlled stage prerequisites](controlled-stage.md), including a non-root account, Python 3.13, PostgreSQL tools, Node 24 and npm. Stop any demo occupying the issuer port first. From `yawn/` run each command sequentially.

```sh
bash scripts/stage.sh verify
bash scripts/stage.sh identity
bash scripts/stage.sh interop
```

Each command starts its own database, worker, web service and local issuer. The defaults are ports 58812 and 58813. A successful check stops the processes and removes its own private/stage-check directory. After a failure, inspect that private directory, confirm the services are stopped, and move the entire directory to protected temporary storage before retrying. Treat it as sensitive. Never attach the directory, an access credential or a browser trace to a ticket.

The last two checks each require an `identity_passed` event. Both use Playwright 1.62.1 and axe-core 4.14.1. The launcher installs Chromium. For another engine, install the matching browser with `.stage-tools/node_modules/.bin/playwright install firefox` or use `webkit` in its place. Set `IDENTITY_ENGINE` accordingly. For WebKit alone, optional `WK_EXEC` selects a trusted local Playwright WebKit executable. Record any version override with the results. Optional `IDENTITY_CAPTURE` points to a new private screenshot directory. Each check inspects seven states at 320, 390, 768, 1024 and 1440 pixels and runs accessibility rules at 390 and 1440. These scans cover only automatically detectable issues.

| Check | What supplies the assertion |
| --- | --- |
| verify | Default disposable issuer with the test method |
| identity | Built-in issuer requiring a password and a one-use number |
| interop | [oidc-provider](https://github.com/panva/node-oidc-provider) 9.16.4 with its own code flow, key metadata and tokens. The launcher runs npm ci using the separate evaluation/identity lockfile. State lives in memory for one run. |

## Evidence to inspect

1. [The browser exercise](../../yawn/enterprise/identity_flow.cjs) rejects a wrong number. The owner and reviewer sign in separately. At /directory/ the owner authenticates again before authorizing the enrolled reviewer. The approval lasts two minutes, works once and is bound to the selected seat.
2. A separate client creates a reviewer with downloads blocked. Duplicate creation returns 409. The owner submits 93 synthetic cost rows and a matching March invoice for USD 164,300. The reviewer requests evidence.
3. The owner responds and the directory disables the seat. The open tab cannot submit a finding or reload the case. A stale reactivation fails. The owner sees the unassigned work, stops delegation and assigns a different reviewer. Stopping delegation alone leaves existing memberships untouched.
4. The replacement supplies an independent finding. Verify a zero difference, retained original finding, absence of the stale submission and matching exported audit history.

In workspace administration, a roster change or 90 days since the last review prompts an access check. Confirm that every reviewer still needs access and downloads. The reminder is advisory and never silently expires a seat.

## Boundaries of the exercise

Both strict issuers share the [challenge verifier](../../yawn/enterprise/stage_factors.py). It checks a PBKDF2 password and an eight-digit [counter code](https://cryptography.io/en/latest/hazmat/primitives/twofactor/) under one process lock. Each subject has eight codes. Five consecutive failures in a minute block further attempts within that window. The robot reads both secrets from one disposable owner-only file and unlinks it. One machine controls both proofs. This cannot establish independent factor custody or a [NIST assurance level](https://pages.nist.gov/800-63-4/sp800-63b.html).

The [client](../../yawn/enterprise/managed.py) uses [code flow and S256 PKCE](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1), an exact callback, state, nonce, pinned issuer and signing key, audience and [fresh authentication time](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest). Strict runs require the signed rehearsal class and [method claims](https://www.rfc-editor.org/rfc/rfc8176.html#section-2) pwd, otp and mfa. A changed identity or insufficient session assurance requires a new sign-in.

The [directory adapter](../../yawn/enterprise/directory.py) implements only these [SCIM User](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1) operations in strict runs. A five-minute bearer grant covers one existing managed subject and workspace. The latest delegation supersedes earlier ones. Calls require loopback, no cookies or browser origin headers, and application/scim+json for writes up to 4096 bytes.

| Operation | Required behavior |
| --- | --- |
| POST /scim/v2/Users | Supply only the User schema, exact externalId equal to the enrolled subject, matching userName and Boolean active. Keep the issued UUID and ETag. |
| GET /scim/v2/Users/{id} | Read the version. A manual suspension returns 409 and the ETag. Reconcile inactive before reauthorizing. |
| PATCH /scim/v2/Users/{id} | Send the PatchOp schema and one replace of active. Supply the current ETag in [If-Match](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.14). Missing or stale versions return 412. Identical current state has no second effect. |

There is no group sync, discovery, bulk provisioning, automatic account creation or permission to grant ownership. For a hosted deployment, first verify HTTPS issuer and key rotation, independent enrollment, recovery and device loss, directory authorization, distributed session revocation, restored membership reconciliation and external audit retention with the intended provider. No corporate identity or customer data participated here.
