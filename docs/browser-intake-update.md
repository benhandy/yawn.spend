# Review billing exports on this device

The local analyzer processes files in a browser worker. Use fictional data for this candidate. It makes no payments, sends no messages and has no connection to a team workspace.

## Start with a question

- **Review a bill** opens a read-only view of one export. Check the dates, amount, source preview and original rows. A sum of records does not verify a printed control.
- **Compare periods** accepts two complete, nonoverlapping periods of equal length and currency. Confirm equivalent scope after reviewing both sources. For calendar months of different lengths, keep both files intact and use an appropriate monthly comparison. Never add or remove days to pass a check.
- **Check an invoice** previews a monthly cost CSV. Attach the matching original invoice JSON after confirmation. The signed difference is the invoice before tax less recorded usage. A positive result means the invoice is higher. Tax stays separate. The result cannot establish the cause, payment or savings.
- **Investigate a gap** accepts an independent usage CSV and statement-detail CSV for the same UTC dates, account and service scope. Each needs the 12 headings shown in the guide. Use one ALL usage entry per day and separate statement lines. Each linked row number leads to the relevant source records. A zero net can still hide daily differences. Absolute movement adds the sizes of those differences and does not measure loss. This checks detail only. A printed statement control needs a separate review.
- **Check a budget** needs complete daily USD totals in exact cents, an explicit limit and the cycle end. Verify that the export covers the entire budget. Recheck a stale budget after the UTC date changes.

A failed replacement keeps the previous result. A newly accepted replacement starts a fresh review. Checking a new invoice against the same costs can compare it to the last distinct accepted invoice in this tab. The issuer must be identifiable. A repeated file, a rejected file and a changed tax amount are separate cases. A different file code alone cannot prove a financial change.

## Compatibility

| Source | Boundaries |
| --- | --- |
| Standard daily export | Up to 500 charges. UTF-8 CSV or TSV, flat JSON or one values-only XLSX sheet in the supported layout. One currency, complete dates. Indistinguishable repeated charges require better source evidence. |
| AWS legacy CUR | Up to 12,000 usage lines. One usage account, payer, service, invoice scope and UTC billing month. The line ID must identify one record. Equal amounts and concurrent intervals can represent independent usage. Review overlap and uncovered-interval warnings. One full payer month with a finalized invoice ID and compatible AWS entity can be checked against one AWS ListInvoiceSummaries response. For supported CUR 2.0 deliveries use the team monthly review. |
| FOCUS | Up to 12,000 USD usage lines in the supported schema. Distinct interval, cost, resource, SKU, price or region evidence is needed to separate records. AWS and FOCUS require consecutive reporting days from the start of the month and exact daily cent totals. Mixed report versions are held. |
| Azure MCA | Up to 12,000 first-party, on-demand actual-cost rows in USD. One invoice, account, profile, subscription and meter category. Each day in the complete calendar month must have one row per meter. A repeated day and meter is held. Use a Microsoft Invoices Get response for the same invoice, account, profile and month. |
| Independent service detail | Two CSVs of up to 500 records and 200,000 bytes each. Closed UTC days, one USD service scope and distinct document references. No printed Total row in this pathway. |
| Invoice | One original JSON response up to 200,000 bytes. Keep fees, discounts, credits, reservations, marketplace items and adjustments for separate review when unsupported. |

One uncompressed native CSV can contain up to 12,000 rows and 4,000,000 bytes. See [measured capacity and source checks](browser-scale.md). All other exports must fit in 1,000,000 bytes before and after gzip decompression. Paired, compressed and saved native exports keep their 4,096-row limit per file. A values-only workbook has an 8,000,000-byte expanded limit. Oversized, multipart, mixed-scope and unknown-column exports require a different workflow. Do not edit the originals. The native readers keep their 500-row default unless the caller explicitly selects a higher bounded limit.

Above 4,096 records or 1 MB, use the original CSV to reopen the review. Period comparison and saved sources are unavailable. Print gives a summary. Full evidence TXT includes all rows.

## Evidence and privacy

Original lines retain their physical row numbers and amounts. AWS and FOCUS show UTC usage intervals. Azure uses meter numbers local to a single export. Exact day sums feed calculations, and a multi-line day is never cited as one original row. The displayed source list and text reports exclude raw native account, invoice, meter and resource IDs. Provider labels, dates, amounts and row references can still be sensitive.

The optional unencrypted `.yawn` file contains the original source exports, including unused fields. Reopening recalculates results and requires renewed confirmation for comparisons. Reattach invoices and re-enter budgets. Independent daily detail uses the two originals again. Text briefs and printouts are local snapshots with no live status or automatic supersession. Keep them with the correct sources. Use the authenticated workspace for controlled report history. Clearing the tab leaves all downloads on disk.

## Reproduce with synthetic data

From the repository root with its Python dependencies, pinned browser assets, Playwright Chromium and axe-core installed, run

```sh
python3 -B -m unittest browserdesk.test_verified_intake browserdesk.test_engine browserdesk.test_revisions browserdesk.test_release browserdesk.test_single_cost
python3 -B -m browserdesk.build --distribution
node browserdesk/intake.cjs reports/distribution.html
node browserdesk/check.cjs chromium reports/distribution.html
node browserdesk/revisions.cjs reports/distribution.html
node browserdesk/references.cjs reports/distribution.html
node browserdesk/brief.cjs reports/distribution.html
```

The intake test generates a 720-hour AWS month totaling USD 240,000 and a 3,600-record Azure month totaling USD 180,000 against a USD 189,000 pretax invoice. An optional second argument points to the original reproducibility kit's `cases` directory. It adds the paired USD 4,000 charges, unequal split, 500 and 501 rows, and the offsetting USD 2,400 daily exceptions. Python tests additionally cover 4,096 and 4,097 rows. These synthetic checks establish the tested boundaries only.
