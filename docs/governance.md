# Workspace governance rehearsal

Run on the trusted local installation with fictional accounts. From Team, open **Exports and retention**. Choose **Switch business → Close account** to review personal access across all workspaces. Owner controls follow the selected business. An account can own one business and have a restricted reviewer seat in another.

| Action | Owner | Reviewer with downloads | Reviewer without downloads |
|---|---|---|---|
| Read accepted evidence and cross-check a pair | Yes | Yes | Yes |
| Download a current brief | Yes | Yes | No |
| Download portable records or the activity snapshot | Yes | No | No |
| Change permissions, retention reminders or team access | Yes | No | No |
| Disable own account | Transfer all ownership first | Yes, if no other ownership | Yes, if no other ownership |

## Review access

1. Open a saved pair in a second browser as a reviewer. Save the brief link. In the owner browser choose **Block downloads** for that seat. The old URL must now return 403. Reopen the comparison to see the updated notice. Re-enable the permission to restore downloads.
2. Download records as the owner. The JSON contains the workspace number, generation, export time, current revision identifiers, versions, accepted evidence and follow-up data. Amounts stay decimal strings. Recheck references to corrected bills. No original uploads, job payloads, invitations, team list or audit stream are bundled. Treat the copy as sensitive. It cannot be revoked. It is a portable record rather than a restorable backup.
3. Record a retention review. Choose 30, 90, 180 or 365 days from the UTC review date, or no reminder. The workspace alerts its owner when due. No bill expires automatically. Set disposition terms separately, then use the [exit procedure](source-review.md) for actual deletion and backup decisions.
4. To leave, transfer ownership to an active reviewer in every business owned. Recheck export settings after changes to membership. A transferred owner becomes a reviewer with the seat’s stored flag. Removing and reinviting a reviewer creates a new seat. Existing and manually invited seats default to downloads allowed. A blocked download cannot prevent manual copying or withdraw prior copies.
5. Enter the current password and confirm closure. This disables the local identity, clears its usable password and removes current seats and invitations. Other sessions lose access on their next request. The address stays reserved, including in activity history. Billing evidence, local verification files, backups and prior exports have independent lifecycles. No external identity is disabled. [Django authentication and logout](https://docs.djangoproject.com/en/5.2/topics/auth/default/) provide the local identity and session primitives.

## Local directory contract

The Python-only fixture accepts a narrow [SCIM 2.0 User resource](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1) from a trusted local caller. A fixture must supply a current owner seat and a separately resolved existing active fictional user. One simulated directory per workspace is assumed.

```python
from enterprise.governance import USER_SCHEMA, sync_reviewer

record = dict(schemas=[USER_SCHEMA], id="9efa4049-1376-4b06-b4ce-22d5e5d65dc0",
              userName="local@sample.test", active=True)
sync_reviewer(owner, subject, record)
sync_reviewer(owner, subject, record | {"active": False})
```

The ID must be a UUID, unique among current directory seats in that workspace. Active creates a reviewer with downloads blocked. Inactive removes only that directory seat. Repeated identical updates in order are idempotent. A directory record cannot take over an invited seat, issue an owner grant or remove an owner. Ownership transfer requires a manual directory reconciliation. No remote requests, SSO, MFA challenge, directory authentication, discovery, ordering guarantee, replay ledger or SCIM HTTP endpoint is provided. A stale active fixture can grant a new seat after removal. Use ordered trusted fixtures only. A hosted adapter needs authoritative subject mapping, signed-in tenant authorization, change ordering, revocation tests and restore reconciliation.

## Verification and migration

Run `YAWN_TEST_DB=test_governance python -m enterprise test enterprise.test_governance` after disposable PostgreSQL setup. Migration 0006 adds two membership fields, a workspace-scoped directory identifier constraint and two reminder fields. Stop writers and migrate before restarting. Before any rollback, preserve the policy and review all access. Reverting 0006 discards restrictions and directory mappings. Keep service offline until restricted seats have been removed or equivalent controls restored. A restored rehearsal database removes reviewers and requires fresh authorization.
