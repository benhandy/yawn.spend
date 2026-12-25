# From a cost export to a service check

## Evidence boundary and release contract

Baseline 323045c. Budget requires date/scope/unit/amount. Spending requires four different fields and a printed Total for close. The owner then supplies two twelve-column evidence files to Check against bill, four file selections in all. A cloud cost report alone is never an independent statement. Preserve two separately obtained sources. Compare only USD usage charges for matching explicit identities and completed UTC days. Keep prior controls, approvals and exact daily cent precision. Retain the raw file hash and source coordinates, never unselected tags or the original export.

The blind panel was sealed before adapter development at SHA-256 `0b5431e3166dd981b5fbd10d60c31be0eba077d9ec922f32df1d4033a2e7d8eb`. Score every case, including holds. No false accepts or rounding. Measure manual steps separately from synthetic machine timings.

## Compatibility decisions

| Source | What the published fields support | Boundary for Budget |
|---|---|---|
| [AWS legacy CUR](https://docs.aws.amazon.com/cur/latest/userguide/Lineitem-columns.html) including Bedrock | [Payer and billing period](https://docs.aws.amazon.com/cur/latest/userguide/billing-columns.html), usage account, product, currency, exclusive UTC interval, Usage unblended cost and [line reference](https://docs.aws.amazon.com/cur/latest/userguide/identity-columns.html) | Target decompressed slash-header CSV. One complete export, no stacking partitions. No CUR 2.0, net rates, reservation or Savings Plan attribution. |
| [FOCUS 1.0](https://focus.finops.org/focus-specification/v1-0/) including [Azure FOCUS](https://learn.microsoft.com/en-us/azure/cost-management-billing/dataset-schema/cost-usage-details-focus) | Provider, billing account, subaccount, service, billing currency, billing and charge intervals, BilledCost | Target CSV with explicit UTC boundaries and Usage only. Ignore alternate price measures. Never treat EffectiveCost as BilledCost. A service can include non-AI resources. |
| [Azure MCA](https://learn.microsoft.com/en-us/azure/cost-management-billing/dataset-schema/cost-usage-details-mca) | Billing currency and cost before credits and tax, usage or purchase date | Existing [cost profile](export-profiles.md) only. Date alone cannot prove a closed UTC interval or distinguish amortization. Request a compatible FOCUS extract. |
| [OpenAI API](https://help.openai.com/en/articles/8554956-understanding-the-usage-dashboard) | Activity export, separate costs | A token count is not a USD charge. No verified stable native CSV contract for this check. |
| [ChatGPT Business and Enterprise](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform) | Workspace billing separate from API charges | Keep seats, prepaid pools and subscriptions separate. No inference from a payment or PDF. |
| [Claude Console](https://support.claude.com/en/articles/9534590-cost-and-usage-reporting-in-the-claude-console) | Cost and activity reports, [API](https://platform.claude.com/docs/en/build-with-claude/usage-cost-api) | API responses do not establish CSV units or complete service intervals. No direct subscription, token or native Console support. |
| [Google Cloud including Gemini](https://docs.cloud.google.com/billing/docs/how-to/cost-table) | Invoice-month cost table CSV, separate [BigQuery exports](https://cloud.google.com/billing/docs/how-to/export-data-bigquery) | Aggregates, nested credits and invoice month cannot establish consecutive UTC service days. No direct profile. |

Specifications establish field meaning. Synthetic projections of documented columns cannot establish compatibility with every vendor download, completeness, origin or actual customer performance.
