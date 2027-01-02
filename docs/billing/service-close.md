# Does recorded usage agree with the service statement?

Run the commands in this guide from `yawn/`.

Use fictional data only. The private Budget screen now offers **Check against bill** for a closed imported USD period. One check compares recorded usage with the issued outlook. A second subtracts recorded usage from the service charges. Neither establishes the amount payable.

## Rehearse a $2,400 difference

Run `python3 ../demo.py` in a fresh checkout. Choose Cedar Research as owner. Use a disposable workspace with no existing bills or active budget. The [four example files](../../yawn/evaluation/close92/example) belong together.

1. Open Budget. Set the account to `Cedar / compute`, USD 180000, April 1–4 2025 inclusive. Confirm and save. Import `daily.csv` and confirm coverage.
2. In Spending, preview `charges.csv`, inspect the printed Total, confirm the scope and save.
3. Return to Budget → Check against bill. Select the saved statement. Load `meter-source.csv` under Usage and `bill-source.csv` under Statement or paste the two CSVs separately. Review the source fields, confirm and save.
4. April 4 accounts for +USD 2,400. Row 5 reports 45,000 in the meter and 47,400 on the statement. Check the issuer's charge detail and contract rates. Download the brief, sign out and open the same check as Cedar’s reviewer. Reviewers cannot change it. Download permission is independent.
5. This historical import creates no prior forecast. To see the full forecast path in a genuine sequence, accept at least three consecutive closed days before the end of an open cycle, then add complete totals after close. The test suite rehearses that sequence on a fictional UTC clock. A late import must never create a retroactive forecast.

## Evidence contract · service-usd-v1

The normal four-column files alone cannot establish account identity and basis. Require separate supporting documents for the two accepted records, with exactly this header in each.

```csv
source,document,account,scope,start,end,currency,basis,date,provider,line,amount
```

Use UTF-8, up to 200,000 bytes and 500 detail rows per document. Repeat stable identity fields on every row. Use distinct document IDs and unique line IDs per source. Use short ASCII references beginning with a letter or digit. The budget label must equal account, space, slash, space, scope. Use ISO UTC dates, USD, and basis `service` only. Usage has source `usage`, provider `ALL` and one amount per day to cents. Statement has source `statement` and the original provider, date, amount and row order of every accepted charge, excluding the printed Total. It supports up to twelve decimal places. Repeated identical charges require source resolution. Both documents must cover every day of the same period. Explicit zeroes require evidence.

Use independent source details. Never construct one side from the other, infer a scope from equal amounts or omit incompatible charges to force agreement. Exclude tax, credits, payments and prior balances from this workflow. If the issuer does not provide a separate service basis, leave the check unresolved. Source text and owner confirmation cannot authenticate a document, detect deliberate relabeling or prove its independence. SHA-256 identifies submitted text after browser decoding and form newline handling, not the original file bytes.

## Lifecycle and rollback

Store normalized lines, source references, text digests, UTC check time, rule and both revision IDs in the current Spending revision. Workspace members can see them. Access and export recheck the seat and current evidence. A held submission leaves the prior check intact. Usage correction requires rechecking the same statement. A corrected statement replaces the old revision and its attachment. Reopening a monitor cannot transfer a bound statement to a different account. Archiving hides the check. Billing erasure removes it with the revision. Downloaded copies remain outside recall. Forecast history follows its own existing retention contract.

Migration 0012 adds a nullable JSON column under the existing forced workspace policy. Stop all writers and take an encrypted checkpoint before migrating. Run normal migrations and restart only together with compatible code. Recovery inventory includes non-null checks. Rehearse recovery against the matching schema and replay deletion receipts before allowing access. Rolling back the column destroys checks. Prefer a forward fix or restore a verified matching code/database pair offline with deletion replay and financial verification. Do not resume an earlier snapshot with unreviewed differences.

Run `python -m evaluation.close92.verify`, `python -m enterprise test enterprise.test_close_review` in the PostgreSQL test environment, and `python3 scripts/check_demo.py` for a disposable browser journey and restart. See [acceptance evidence](../../yawn/evaluation/close92/README.md).

## What did we know when we made the decision?

On a saved service check or a matched monthly AWS invoice, open **Trace the decision to the bill**. The same figures travel with an authorized text download. The last owner note during the cycle and before the first close sets the decision date. An update after the final UTC day cannot replace it, even when the final import arrived late. The original stage, note, follow-up date and revision remain visible.

Only a previously issued, eligible outlook with the same accepted rows, terms and result as the note qualifies. The first or last outlook of the cycle may be different. An archive starts a fresh history. A later forecast cannot fill a missing one. Native source changes that conflict with the original billing identity block this comparison. Standalone monthly observations without an accepted daily budget history stay separate.

The fictional AWS regression starts with a $240,000 outlook. Revising an observed day adds $100. Later days came in $200 below projection, so recorded usage is $239,900. The $2,500 pretax gap and $19,392 tax bring the invoice to $261,792. The gap may include other services or adjustments. Verify those against itemized charges before drawing conclusions. Neither the note nor the invoice establishes that an action occurred, saved money or settled a balance.

Run `python -m enterprise test enterprise.test_close_review enterprise.test_issued enterprise.test_invoice` in the disposable PostgreSQL environment.

## When totals agree but dates differ

**Budget → Daily statement check** compares service charges minus recorded usage for each complete UTC date. Each day contributes its unsigned difference to absolute movement after its statement lines are summed. Opposite differences on the same date can therefore remain invisible. A daily usage total alone cannot identify which provider caused a difference.

For example, start with $45,000 per day for April 1–4. On the statement use $42,600 on April 3 and $47,400 on April 4. Both sources total $180,000. The $0 net difference still leaves two exceptions, −$2,400 and +$2,400. Their absolute movement is $4,800. Treat that figure as a reason to check the allocation with the issuer. It creates no amount due. Expand each date for the source rows or download the brief for the checked revisions. A corrected source requires another check.
