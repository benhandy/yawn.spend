# Workspace governance rehearsal

Run the commands in this guide from `yawn/`.

Run on the trusted local installation with fictional accounts. From Team, open **Review access and audit history** to inspect the current roster and **Exports and retention** to schedule a retention review. Choose **Switch business → Close account** to review personal access across all workspaces. Owner controls follow the selected business. An account can own one business and have a restricted reviewer seat in another.

| Action | Owner | Reviewer with downloads | Reviewer without downloads |
|---|---|---|---|
| Read accepted evidence and cross-check a pair | Yes | Yes | Yes |
| Download a current brief | Yes | Yes | No |
| Download portable records or the activity snapshot | Yes | No | No |
| Change permissions, retention reminders or team access | Yes | No | No |
| Disable own account | Transfer all ownership first | Yes, if no other ownership | Yes, if no other ownership |

## Review access

1. Open a saved pair in a second browser as a reviewer. Save the brief link. In the owner browser choose **Block downloads** for that seat. The old URL must now return 403. Reopen the comparison to see the updated notice. Re-enable the permission to restore downloads.
2. Download Spending records as the owner. For monthly sources, cases, findings, issued copies and closing decisions use the separate [Monthly records ZIP](../billing/period-close.md). Its generation appears under Data controls in the workspace activity history. The Spending JSON contains the workspace number, generation, export time, current revision identifiers, versions, accepted evidence and follow-up data. Amounts stay decimal strings. Recheck references to corrected bills. No original uploads, job payloads, invitations, team list or audit stream are bundled. Treat the copy as sensitive. It cannot be revoked. It is a portable record rather than a restorable backup.
3. Record a retention review. Choose 30, 90, 180 or 365 days from the UTC review date, or no reminder. The workspace alerts its owner when due. No bill expires automatically. Set disposition terms separately, then use the [exit procedure](../workspace/source-review.md) for actual deletion and backup decisions.
4. To leave, transfer ownership to an active reviewer in every business owned. Recheck export settings after changes to membership. A transferred owner becomes a reviewer with downloads blocked. New invited and directory seats also start blocked. Existing seats keep their previous permissions on upgrade. Removing a reviewer and adding the same person again creates a new seat. Reopen the workspace to use the new grant. A blocked download cannot prevent manual copying or withdraw prior copies.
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

The ID must be a UUID bound to a single local subject in the workspace, even after deprovisioning. Active creates a reviewer with downloads blocked. Inactive removes only that directory seat. Repeated identical updates in order are idempotent. A directory record cannot take over an invited seat, issue an owner grant or remove an owner. Ownership transfer requires a manual directory reconciliation. Use the optional keyword argument `revision=1` and increase it for each change from a trusted directory adapter. Old and conflicting updates are refused, while an identical retry is harmless. Unversioned calls support an initial grant and withdrawal only. Reactivation requires an explicit later revision. Manual removal also blocks an active replay until the directory records an inactive state. An older cluster lacks disabled-seat markers, so independently reconcile directory state before enabling any adapter. Directory records also block bypass by manual invitation. Only the [strict identity rehearsal](identity-check.md) adds scoped HTTP calls and a sign-in challenge. A hosted adapter needs authoritative subject mapping, signed-in tenant authorization, change ordering, revocation tests and restore reconciliation.

## Verification and migration

Run `YAWN_TEST_DB=test_governance python -m enterprise test enterprise.test_governance` after disposable PostgreSQL setup. Migration 0006 adds two membership fields, a workspace-scoped directory identifier constraint and two reminder fields. Stop writers and migrate before restarting. Before any rollback, preserve the policy and review all access. Reverting 0006 discards restrictions and directory mappings. Keep service offline until restricted seats have been removed or equivalent controls restored. A restored rehearsal database removes reviewers and requires fresh authorization.

## Access review and activity

The owner can block or allow a specific reviewer’s brief downloads, remove access or record that the current roster and outstanding invitations were reviewed. A changed roster, new case assignment or competing action invalidates a stale form. Cases survive seat removal. Use the reassignment link to send a new request locally. Access review and retention review are independent decisions.

Filter **Audit history** by activity, acting seat or inclusive UTC dates. Each download contains the exact filtered event set through the displayed event number, up to 1,000 events. Narrow the filter if there are more. The JSON omits names, addresses, raw action strings, financial values, file names, credentials and deletion receipt references. Seat numbers, event numbers and times still need protection. Older events can lack seat attribution. Unknown details are withheld. An export records its own later event. The earlier 50-event exit snapshot remains separate.

Migration 0023 adds nullable acting and affected seat numbers to the append-only runtime audit table and an owner-only directory watermark under forced row security. The watermark survives billing erasure and ownership transfer. Workspace closure removes it. Keep the service offline during migration, apply runtime grants and check readiness before use. Restoring an earlier schema loses these controls. Reconcile disabled subjects and preserve the audit archive before any rollback.
