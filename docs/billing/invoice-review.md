# Original invoice review

Run the commands in this guide from `yawn/`.

See [provider review](provider-review.md) for the subsequent Azure monthly comparison and OpenAI and Claude cost previews. The matrix below records the PR 94 baseline.

## Release contract

At 077280e the demonstrated path required a 12-column issuer statement with a separate printed control, alongside a cost report. A four-column bill required supplementary detail. Preserve both contracts. For a documented AWS monthly invoice, accept original JSON without transcribing it into a statement, and never synthesize daily charges. Compare the whole invoice before tax with the cost report carrying the same invoice ID. A residual can include other services or differing rates. Even zero cannot establish completeness.

Independent synthetic panel sealed before implementation at SHA-256 `df6d940c67b96b9b70c3f5b21f9edb844152489e6040a3bffea38449348431ce`. Score exact outputs and required holds separately.

## Compatibility decisions

| Source | Decision |
|---|---|
| [AWS ListInvoiceSummaries](https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/API_invoicing_ListInvoiceSummaries.html) and [InvoiceSummary](https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/API_invoicing_InvoiceSummary.html) | Original response or [CLI JSON](https://docs.aws.amazon.com/cli/latest/reference/invoicing/list-invoice-summaries.html), distinct from the [PDF](https://aws.amazon.com/about-aws/whats-new/2025/11/get-invoice-pdf-api/). Single monthly commercial invoice. Match [CUR billing fields](https://docs.aws.amazon.com/cur/latest/userguide/billing-columns.html). No live calls. |
| [OpenAI API](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform) and [ChatGPT](https://help.openai.com/en/articles/12356340-finding-past-chatgpt-invoices) | Separate billing systems. An available invoice and an activity export do not establish a contract for joining seats or tokens to service charges. |
| [Claude API](https://support.claude.com/en/articles/16608069-understanding-your-claude-api-invoices) | Keep credits, subscriptions and API usage distinct. No verified document-to-export scope mapping. |
| [Azure invoice and usage](https://learn.microsoft.com/en-gb/azure/cost-management-billing/manage/download-azure-invoice-daily-usage-date) and [invoice API](https://learn.microsoft.com/en-us/rest/api/billing/invoices/get-by-billing-account?view=rest-billing-2024-04-01) | Billing profile, prepayments, credits and amounts due need separate checks. The current service profile cannot establish equivalent account coverage. |
| [Google Cloud](https://docs.cloud.google.com/billing/docs/how-to/cost-table) | Invoice-month cost table exports can include adjustments. A cost table and another rendering of it do not establish independent evidence. |
| [FOCUS Invoice Detail](https://focus.finops.org/docs/specification/v1-4/datasets/invoice-detail/) | A separate dataset with invoice IDs and charge categories. No assumption that a sum of BilledCost is an independently printed issuer control. |

Only synthetic examples have been exercised. A format match is not authentication or a guarantee of provider coverage.

## Run a fictional month

Run `python3 ../demo.py` in a clean checkout. Choose Cedar Research as owner, then Budget → Monthly AWS invoice. The two download links on this screen belong together. They are separate from the older daily statement exercise.

1. Start with the [original-format invoice JSON](../../yawn/evaluation/invoice94/example/invoice.json) or the [finalized cost CSV](../../yawn/evaluation/invoice94/example/cost.csv). To enter costs choose Budget → Start with an AWS CUR or FOCUS export. Set an approved limit of 250000 and confirm the scope. When importing the invoice first, save it and return after accepting costs.
2. Open Monthly AWS invoice. Verify USD 242,400 before tax plus USD 19,392 reported tax equals USD 261,792. Compare the pretax amount with USD 240,000 in the cost report. Investigate the remaining USD 2,400. The summary cannot identify the day, prove an overcharge, or establish whether other services were billed.
3. Review both sources, confirm, save and download the brief. Sign out and reopen the review as Cedar’s reviewer. Download rights are separate. A retrospective upload cannot create a historical forecast. For an actual sequence in the simulator start with a partial month of fully closed days and update after close.
4. To correct an invoice open the document section. Check the prior amount, provide a complete replacement and explicitly confirm. Replacing cost evidence invalidates the current check. Reconfirm it after checking the new rows. A failed upload leaves the last accepted evidence intact.
5. Archive after review. Import the next complete calendar month. The monthly view compares only adjacent checked invoices from the same issuer and scope with different IDs. It reports dollar changes and compares the exact ratios of cost to days. A corrected prior cost import without a new check suppresses the comparison. The equal-length daily Spending rules are unchanged. No pruning, padding or calendar attribution.

## Source requirements

Obtain one unmodified AWS ListInvoiceSummaries result with the full breakdown from an authorized billing administrator. This is a structured API or CLI response, not a console PDF or a new integration. No cloud connection or credentials are required here. Do not hand-build a missing control. If the source lacks a required field, request the complete record.

- JSON up to 200,000 bytes, exactly one monthly buyer INVOICE, ANNIVERSARY, AWS billing entity, named issuer, AccountId, InvoiceId, BillingPeriod year and month. Require BaseCurrencyAmount in USD with TotalAmountBeforeTax, AmountBreakdown.Taxes.TotalAmount and TotalAmount as nonnegative decimal strings. Include explicit zero tax when reported. Check supplied breakdowns, subtotal and equivalent currency views. Hold pagination, contradictory currency, exchange, marketplace or consolidated billing, refunds, cancellations and nonzero fees or discounts. See [reader](../../yawn/enterprise/invoice_math.py) and [amount semantics](https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/API_invoicing_AmountBreakdown.html).
- Use the [supported legacy CUR subset](native-billing.md). Require the same finalized bill/InvoiceId on every row, payer equal to the usage account and invoice account, one service, matching issuer fields when present and the full UTC month. Earlier accepted reports without retained IDs require a fresh export. If adding an ID column changes layout, export your review and archive before starting the new cycle.
- The invoice may include additional activity. A matched ID identifies related records, not complete coverage or independent origin. Never use the invoice to construct a cost report or the reverse. This workflow never generates a daily statement. Use the [separate service check](service-close.md) for itemized attribution.
- Text PDFs up to 1 MB and 12 pages are inspected in the bounded parser. Selected labels, tentative amount strings and extracted page/line references are shown transiently. Verify them visually. Text order, signs and localization can be ambiguous. No OCR, PDF acceptance, inferred line items or transfer of PDF values into a saved check. Scans, unsupported encodings and protected documents need a structured alternative. CSV and values-only XLSX charge intake remains separate.

## Operations

Migration 0013 adds a nullable register to the tenant-protected BudgetWatch row. Apply migrations before serving with the new code. A signed 15-minute preview is bound to seat, session, workspace generation and budget state. The source JSON is discarded. Accepted records retain issuer, payer, invoice ID, dates, exact controls, digest, revision, scope and import reference under the existing access and erasure rules. The local register is capped at 120 accepted entries including revisions. It is not a permanent invoice archive. A brief is generated for the current pair only. Audit actions distinguish invoice receipt, check and export.

Use a verified offline snapshot before migration. Prefer forward fixes. Reversing 0013 drops the register. Restore matching code, dependencies and database together with deletion replay and inventory verification. Never reintroduce a stale database to recover deleted evidence.

Run `python -m evaluation.invoice94.verify` and `python -m enterprise test enterprise.test_invoice` with repository dependencies and the disposable PostgreSQL test environment. Use `python3 scripts/check_demo.py` for clean install and offline journeys and `bash enterprise/rehearse.sh` for encrypted recovery. See [evaluation notes](../../yawn/evaluation/invoice94/README.md).

## An issuer correction on the same cost export

In **Budget → Monthly invoice**, preview a corrected invoice and open **Compare the correction**. This comparison requires consecutive checks for the same month, account, issuer, invoice ID, terms and accepted cost import. A different export requires a fresh check. Both source fingerprints remain available with the saved comparison. A matching subtotal establishes arithmetic agreement only.

For example, with $240,000 recorded against a $230,000 limit, an invoice moving from $242,400 to $240,600 before tax leaves $600 unexplained. The pretax gap narrowed by $1,800. If tax fell from $19,392 to $19,248, the invoice including tax fell by $1,944. Recorded usage is still $10,000 over budget. Ask the issuer for the itemized charges behind the remaining $600. The review makes no savings or payment claim.
