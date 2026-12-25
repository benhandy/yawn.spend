# Original invoice review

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
