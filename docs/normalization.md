# When a total appears on every line

Open [this fictional invoice](../examples/imports/repeated.csv) in Workspace. Four rows give 1,260 + 400 − 160 + 150 = USD 1,650 in charges. The 10% tax applies to 1,500. The invoice repeats its total, payment and due on every line. One recorded USD 470 payment leaves USD 1,180 due. The disputed USD 400 is included once. Check it with the issuer before paying. Open **How we read this** for source locations. Nothing in this review authorizes a payment.

## What the reader checks

1. The local, single-file path in `evidence/ordinary.py` probes a bounded shape. CSV, TSV and values-only XLSX use the existing table decoder. JSON arrays, record streams and a single parent with one item collection share expansion limits. A recognized repeated page heading can be skipped. A repeated charge cannot.
2. `shapes.Block` retains every column and logical record. `meanings.roles` uses a closed vocabulary and the surrounding headings. A line amount and a repeated control are different roles. Unknown layouts may go to another existing reader. Once the new reader claims a ledger, a failed check ends that interpretation.
3. `normalize.Ledger` keeps source cells, signed lines and witnesses to each control. Invoice and account keys must agree within their namespaces. Billing windows must agree. Service windows can differ. A department cannot link invoices. Separate complete groups require an explicit selection. A single anonymous workbook summary can be confirmed only against a consistent item table. Some exports put the invoice ID and controls on just the first line. The remaining rows must have distinct line IDs, the same currency, and no competing controls. The reader checks their arithmetic before asking whether the issuer associates those lines with the invoice. Use issuer records to establish the relationship. Matching amounts alone cannot establish it.
4. In one decimal convention, every copy of a control must agree. The existing settlement checks use integer trillionths. Extensions must match exactly, including a supported per-million-token or per-thousand-request price basis. Tax percentages must reproduce the printed amount using the existing minor-unit rule. Invoice-wide credits are signed negative, invoice discounts and payments are positive deductions. Repeating a deduction does not multiply it. Neither public rates nor missing payments are assumed.
5. The trust contract distinguishes a printed balance from checked arithmetic. With an unexplained gap, `checkedItemSum` may survive when charges independently agree with the invoice total. No checked payable or comparison is released. A dispute can coexist with correct arithmetic. A standalone notice can preserve a dispute warning without supporting a monetary claim. Silence supplies no evidence of clearance. A usage-only file can be supplemented with charges. New choices expire on replacement. Undo or decline to withdraw the link.

## Boundaries and extension

One item table and at most one summary are supported here. Existing specialized readers handle other supported registers. Scope identifiers, tab names, status words, units, tax bases and adjustments are intentionally restricted. Free text cannot establish completeness or external settlement. Source locations use worksheet rows and columns or logical JSON records and field roles. The evidence list caps line detail at 100. Large ledgers with repeated fields can need significantly more memory and time than flat cost reports. Unfamiliar statements still need human review. No new provider integration, AI dependency or agent authority is involved.

To extend the reader, add equivalent and conflicting examples in the same change. Preserve identity namespaces, reject contradictory qualifiers, keep signs and scales exact, and verify stale choices. Never turn a header guess or a coincidental amount match into a relationship. Run from the repository root with Python 3.11 or newer.

```sh
PYTHONPATH=tests python3 -B -m unittest test_shapes test_meanings test_normalization test_trust
python3 -B -m unittest discover -s tests
```
