# Close a month and defend a later change

Run the commands in this guide from `yawn/`.

Use the local Team demo with fictional USD records. A billing owner and a separate reviewer check one provider and scope per workspace. This is a recorded financial review. Accounting entries, payment authority, invoice authenticity, a supplier connector and legal approval are outside its scope. See the [acceptance gates](../research/close-acceptance.md).

## Run the exercise

1. Launch `python3 ../demo.py` and choose **Cedar Research → Open review desk · Owner**. For a new month choose **Review a bill**. Select the complete supported delivery and its invoice, or add the invoice later. Review the original record count, dates, identity, direct AI, infrastructure, unknown use, tax and signed pretax gap. [Intake rules and capacity](financial-intake.md) and [invoice boundaries](invoice-review.md) describe what can be compared. An observation, a missing invoice or a nonzero difference cannot close.
2. Use the month link to open the close. Optionally set a direct AI target. A positive variance is above this owner-entered target. The separate Budget monitor keeps its own coverage and forecast history. A change in daily pace compares exact period totals per calendar day before rounding for display. It cannot separate volume from unit price or verify savings.
3. Request a check. Assign a current reviewer and set the UTC due date. Switch to **Reviewer** at the same desk. Inspect the named sources and record a finding against that revision. A response request permits one structured response. A departed reviewer, new source or dispute requires attention. The owner can reassign work, request clarification or resolve the case. Read the [investigation guide](cases.md).
4. With matched eligible evidence, resolved questions, a current independent verification and no prior close blocking this comparison, the owner may confirm the close. The same transaction issues a brief when needed and records the exact edition. A separate brief can describe an open discrepancy. Issuing that brief never closes the month. Retrieve its text, print the dated view or download the close record. Check the live issue history before relying on a saved copy.
5. Return to the desk after a correction. A revised cost delivery or invoice can return the source close and a dependent comparison to review. An unchanged invoice can conceal a material movement. Check **Evidence** for the original versus revised figures, finish the earlier month and then reissue the affected comparison. Existing findings on unchanged evidence remain available. An owner can also reopen a closed period with a reason. The prior record remains in history.

### Worked example

For Cedar, May has USD 182,900 of direct AI and a target of 180,900. The full recorded USD 192,200 agrees before tax. USD 6,200 of infrastructure and 3,100 of unclassified use stay separate. The original April export has USD 180,000 of direct AI. A correction moves 1,500 to storage, keeping recorded charges at USD 189,000. May's comparison changes from +2,900 to +4,400. Daily direct AI fell by 50 versus revised April because May has an extra day. May has no new expenditure from this correction. March stays closed.

## Records and access

The Django application accepts a selected workspace seat. Server checks and PostgreSQL policies scope monthly tables. The lock on the selected workspace serializes writes. Confirmation tokens depend on the live seat, source, comparison, questions, reviewer roster, last decision and issue context. Refresh after a conflict. A repeated action must never silently issue another copy.

| Stored record | Lifecycle |
|---|---|
| CostReview | Accepted normalized source rows, coordinates, identity, digest, invoice fields and revision. Original supplier bytes stay with the sender. |
| ReviewCase, CaseEvent, CaseResponse | Question, owner history and one structured response per requested round. Reopening preserves earlier findings. |
| BriefIssue | Edition with exact text, source and comparison references and decision context. [Issue history](issued-reviews.md) explains exports. |
| CloseEvent | Append-only target, close, return or reopen. A close pins the exact text hash, owner, reviewer's response, source and prior decision where present. Receipts report currency and status at download. |
| DirectoryWatermark and audit | Ordered directory changes and scoped activity. [Administration](../operations/governance.md) explains access review and activity export. |

An owner can download **Monthly records** from the desk. Treat the archive as sensitive. It includes normalized JSON Lines, evidence metadata, exact issued text, issue metadata, cases, events, responses, decisions and a SHA-256 manifest. Verify every file before use. A row contains its combined CSV position, group index, day, meter or line, resource digest, amount and any retained interval or measurement. Amounts use decimal strings. Keep originals separately. The ZIP has a 512 MB expanded ceiling, including its manifest, and requires temporary disk. A failed export returns no partial file. It cannot restore the service. Spending statements, access history and original files have separate custody. Erasing the workspace removes retained financial records, including close events, and cannot recall downloads. Operating audit and deletion records follow separate policies.

## Repeat and recover

Use the [pinned CI tools](../../.github/workflows/offline.yml) and run `python3 scripts/check_demo.py` from a clean committed checkout. This creates a disposable demo. The month-end section generates a synthetic corpus and exercises two organizations in separate role sessions, three months each, a late revision, two reissues, historical retrieval and a checked ZIP. Never point the test at an existing workspace. For a second browser, generate an empty disposable demo and run the following with its own URL, results path and the matching installed engine.

```sh
python3 -m evaluation.month_end.fixtures "$TEMP_DIR/corpus"
node enterprise/month_end.cjs "$DISPOSABLE_DEMO_URL" "$TEMP_DIR/corpus" "$TEMP_DIR/files" firefox
python3 -m evaluation.month_end.verify "$TEMP_DIR/corpus" "$TEMP_DIR/files"
```

Migration 0022 adds decisions, 0023 adds ordering and audit references. Never backfill signoff from issued briefs. Stop all writers, check a matched backup and deletion ledger, apply migrations and grants, and check runtime health before reopening. Rollback requires matched earlier source and database plus deletion replay. Follow the [operations runbook](../operations/close-operations.md) for diagnostics, retention boundaries, stage isolation, recovery and rotation. The [browser build](../analyzer/browser-scale.md) is separate and remains subject to the [distribution hold](../browser-release.md).
