# When a total appears on every line

Open [this fictional invoice](../../yawn/examples/imports/repeated.csv) in Workspace. Four rows give 1,260 + 400 − 160 + 150 = USD 1,650 in charges. The 10% tax applies to 1,500. The invoice repeats its total, payment and due on every line. One recorded USD 470 payment leaves USD 1,180 due. The disputed USD 400 is included once. Check it with the issuer before paying. Open **How we read this** for source locations. Nothing in this review authorizes a payment.

## What the reader checks

1. The local, single-file path in `evidence/ordinary.py` probes a bounded shape. CSV, TSV and values-only XLSX use the existing table decoder. JSON arrays, record streams and parents with named schedules share expansion limits. A recognized repeated page heading can be skipped. A repeated charge cannot.
2. `shapes.Block` retains every column and logical record. `meanings.roles` uses a closed vocabulary and the surrounding headings. A line amount and a repeated control are different roles. Unknown layouts may go to another existing reader. Once the new reader claims a ledger, a failed check ends that interpretation.
3. `normalize.Ledger` keeps source cells, signed lines and witnesses to each control. Invoice and account keys must agree within their namespaces. Billing windows must agree. Service windows can differ. A department cannot link invoices. Separate complete groups require an explicit selection. A single anonymous workbook summary can be confirmed only against a consistent item table. Some exports put the invoice ID and controls on just the first line. The remaining rows must have distinct line IDs, the same currency, and no competing controls. The reader checks their arithmetic before asking whether the issuer associates those lines with the invoice. Use issuer records to establish the relationship. Matching amounts alone cannot establish it.
4. In one decimal convention, every copy of a control must agree. The existing settlement checks use integer trillionths. Extensions must match exactly, including a supported per-million-token or per-thousand-request price basis. Tax percentages must reproduce the printed amount using the existing minor-unit rule. Invoice-wide credits are signed negative, invoice discounts and payments are positive deductions. Repeating a deduction does not multiply it. Neither public rates nor missing payments are assumed.
5. The trust contract distinguishes a printed balance from checked arithmetic. With an unexplained gap, `checkedItemSum` may survive when charges independently agree with the invoice total. No checked payable or comparison is released. A dispute can coexist with correct arithmetic. A standalone notice can preserve a dispute warning without supporting a monetary claim. Silence supplies no evidence of clearance. A usage-only file can be supplemented with charges. New choices expire on replacement. Undo or decline to withdraw the link.

## Boundaries and extension

The rectangular path supports one item table and at most one summary. Existing specialized readers handle other supported registers. Scope identifiers, tab names, status words, units, tax bases and adjustments are intentionally restricted. Free text cannot establish completeness or external settlement. Source locations use worksheet rows and columns or logical JSON records and field roles. The evidence list caps line detail at 100. Large ledgers with repeated fields can need significantly more memory and time than flat cost reports. Unfamiliar statements still need human review. No new provider integration, AI dependency or agent authority is involved.

To extend the reader, add equivalent and conflicting examples in the same change. Preserve identity namespaces, reject contradictory qualifiers, keep signs and scales exact, and verify stale choices. Never turn a header guess or a coincidental amount match into a relationship. Run from `yawn/` with Python 3.11 or newer.

```sh
PYTHONPATH=tests python3 -B -m unittest test_shapes test_meanings test_normalization test_trust
python3 -B -m unittest discover -s tests/unit
```

## One invoice with supporting schedules

Upload [the fictional JSON example](../../yawn/examples/imports/schedules.json). Compute and storage add to USD 800. Two distinct receipts reduce the printed balance to USD 600. Open **How we read this** to locate the sources. Change one receipt ID to match the other and upload the new copy. The balance should now be withheld, even though the numbers still add up.

| Reader | Positive evidence | Why a file might stop |
| --- | --- | --- |
| `sections` | Named fields or summary, one item table, optionally a receipt register | Different identity namespaces, unrecognized sections, incomplete scope |
| `streams` | Invoice parent and named children, or explicitly scoped events | Orphan payment, repeated transaction, ambiguous adjustment |
| `columns` | Explicit charge and adjustment headings with invoice, currency and settlement controls | Unknown financial field, duplicate deduction, ambiguous units |
| `normalize` | Consistent source cells and independently checked settlement | Conflicting billing periods or decimal conventions |

A receipt lacking an invoice number can prompt one question when there is one eligible receipt, one invoice and no conflicting link. The amount remaining is conditional. Check your records before answering. Decline to withhold the balance. Undo or replace to correct it. Confirmation is tied to the document bytes and number interpretation. An arithmetic match alone cannot establish ownership. An array of self-contained invoices can offer a selection after checking each one. No shared payment is broadcast to the array.

## What each number means

The ledger retains source positions, separate scope and transaction identities, rate bases and repeated controls. Identical copies share one witness plus a count. Different spellings must agree after parsing. A numeric convention can be eliminated by syntax. A conveniently matching total or discount cap cannot choose the convention.

The invoice reader exposes `evidence.facts` with exact major-unit decimal strings, currency, role, status, source and calculation basis. The item sum points to the first contributing line. The evidence disclosure lists the first 100 line calculations on large bills. `locations` keeps coordinates in place of raw customer identifiers. `confirmations` identifies the user's assumptions. `assertions` indexes monetary text produced by the local invoice formatters by response path and character offset, including conditional options and failed checks. A rendering index is for audit only. Consumers must check the fact and its scope.

A reported receipt, an arithmetically checked balance and a dispute are separate findings. A dispute can survive a refusal without a known amount. Missing status gives no assurance. A verified balance means the supplied numbers agree. It establishes neither account ownership nor permission to pay. Usage counts and list prices do not establish contract rates. These readers cannot alone establish savings, start a forecast or approve a model change. Existing specialized imports retain their own eligibility checks.

The parser uses bounded local decoding. It cannot read arbitrary PDFs, execute formulas or safely interpret every free-form label. A different provider on each line needs a common issuer. Two billing windows need separate invoices or explicit service dates. Ask for a corrected export when evidence conflicts.

To add a reader, claim only a positively identified shape. Return no candidate for unrelated formats. Once claimed, reject unexplained columns and contradictory controls. Preserve source coordinates and route every amount through settlement. Include a valid example, a one-field contradiction and a representation change.

```sh
PYTHONPATH=tests python3 -B -m unittest test_sections test_streams test_financial_columns test_document_notices test_monetary_provenance
```

## When charges and adjustments are separate

A statement may label a **service subtotal** without printing a tax-inclusive invoice total. The `recap` reader requires one item schedule under a single invoice and currency. It independently checks the subtotal against all service lines. The balance then has to match charges plus stated tax, less applied credits and receipts. Missing deductions remain absent. A lower balance alone is never proof of payment. A service subtotal can be verified even when a balance is unavailable.

For these statements, `total` is the service subtotal before adjustments. Inspect the fact role and signed entries in `bridge` before comparing documents. The checked service subtotal alone cannot enable a downstream comparison. An invoice-level dispute gives no line-level evidence. The local reader also accepts explicitly paired service and amount arrays of equal length. Unequal lengths, additional arrays and unknown qualifiers require a clearer export.

Run `PYTHONPATH=tests python3 -B -m unittest test_recap` for positive and contradictory examples.
