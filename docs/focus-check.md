# When a zero balance hides two discrepancies

The standalone local checker compares a narrow CSV projection of [FOCUS 1.5 Cost and Usage and Invoice Detail](https://focus.finops.org/docs/specification/v1-5/features/invoice-reconciliation/). It matches each non-tax invoice detail ID to all supplied charge rows referencing that ID. Category boundaries are strict. An explicit tax row on the invoice side is required, including for a zero tax amount. Credits and signed adjustments remain separate. Raw identifiers stay out of the returned JSON.

This is a read-only accounting control. It does not issue, close, or approve a Team review. It does not establish supplier identity, delivery completeness, posting authority, invoice payment, AI attribution, or compliance with the complete FOCUS specification.

## Run the fictional exercise

Use the locked Team environment. From the source root run the following in a private local directory.

```sh
umask 077
scratch=$(mktemp -d)
python -m evaluation.enterprise_finance.focus_lines "$scratch/lines"
python -m enterprise.focus_check "$scratch/lines/usage.csv" "$scratch/lines/detail.csv"
python -m enterprise.focus_check "$scratch/lines/usage.csv" "$scratch/lines/offset.csv"
```

The first control agrees line by line and returns 0. The second returns 3 because the first invoice detail exceeds recorded cost by USD 125 and the second is lower by USD 125. Their pretax residual is zero. Every discrepancy must be investigated. A missing posting, unsupported interpretation or mixed scope returns 2 without partial results.

The fixture has 65 non-tax postings, five non-tax invoice details, one invoice tax line, USD 31,769.990000000031 pretax and USD 31,869.990000000031 gross. The unrounded comparison preserves twelve decimal places. A physical row number starts at 2 after the header. Match the SHA-256 references to the original files before inspecting source positions. Keep the output private.

## Supported query result

Use only complete single-month projections produced by a trusted source, with original headers and all source rows. Never delete a row, tax, correction or unknown column to obtain an agreement. Check the query, filters, invoice population and period boundaries independently.

| Applies to | Required headings |
|---|---|
| Both | InvoiceIssuerName, BillingAccountId, InvoiceId, BillingCurrency, BillingPeriodStart, BillingPeriodEnd, InvoiceDetailId, ChargeCategory, BilledCost |
| Cost and Usage | ChargePeriodStart, ChargePeriodEnd, SubAccountId, ServiceName, SkuId, ResourceId, ChargeClass |
| Invoice Detail | InvoiceIssueStatus, PaymentCurrency, PaymentCurrencyBilledCost, ReferenceInvoiceId |

- Two ordinary UTF-8 CSV files, single-line records, at most 4,096 cost rows and 1,000 invoice rows. Combined size plus four framing bytes must fit 1,000,000 bytes. Headings may be reordered. Processing uses the bounded isolated application child.
- One closed calendar month, UTC whole seconds ending in Z, exclusive period end. Use USD in both views and identical billed amounts. Require [Issued](https://focus.finops.org/docs/specification/v1-5/columns/invoice-detail/invoice-issue-status/) status. No reference invoice, corrections, currency conversion or aggregation across categories.
- One invoice detail per ID. Use nonnegative Usage, Purchase and Tax, nonpositive Credit and signed Adjustment. Other [category interpretations](https://focus.finops.org/docs/specification/v1-5/columns/invoice-detail/charge-category/) need a separate control. Tax goes on the invoice side only.
- Require distinct, non-overlapping charge intervals within each subaccount, service, SKU and resource. Every non-tax ID must have charges, and every supplied charge must reference a non-tax detail. Missing intervals do not establish no usage. Require simple nonempty IDs. Keep all more complex or ambiguous cases on hold.

For native Azure and AWS deliveries with a separately pinned control register, see [supplier months](supplier-cycle.md).
