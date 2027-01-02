# Check a provider bill

Run the commands in this guide from `yawn/`.

For a file spanning several services or subscriptions, start with [Review Azure or AWS files](deliveries.md).

Run `python3 ../demo.py` in a checkout. Choose Cedar Research as owner, then **Budget → Provider review**. Only use fictional files. Try the [Azure invoice](../../yawn/evaluation/multi95/example/azure.json) and [actual costs](../../yawn/evaluation/multi95/example/azure.csv) in either order. Choose Review file, supply the second file and compare. Check the scope before saving. A reviewer can inspect the row references and download a brief if permitted.

Cedar’s fictional April invoice comes to **$204,120**. Tax accounts for $15,120. The $189,000 subtotal exceeds $180,000 of reported Azure OpenAI usage by **$9,000**. Check other services and subscriptions before investigating rates. That difference alone cannot establish overbilling. Tracing the first and last 15 days gives $82,500 and $97,500 respectively. These are CSV amounts. The invoice supplies no daily allocation.

## Compatibility since PR 94

All new examples are synthetic projections of published schemas. No live credentials, customer exports or verified portal downloads were used. A profile recognizes structure. It cannot authenticate a source or establish completeness.

| Product | Previously | Now | Forecast and statement boundary |
|---|---|---|---|
| Azure, including Azure OpenAI | No native monthly comparison | [Microsoft Invoices Get](https://learn.microsoft.com/en-us/rest/api/billing/invoices/get?view=rest-billing-2024-04-01) JSON with [MCA actual cost details](https://learn.microsoft.com/en-us/azure/cost-management-billing/dataset-schema/cost-usage-details-mca) CSV. Saved monthly comparison, correction and adjacent months | No custom statement for this subset. No Azure forecast join |
| AWS, including Bedrock | Monthly comparison | [AWS summary and finalized CUR](invoice-review.md) retained. Current checked invoice shown alongside Azure | Existing issued forecast when eligible. No custom statement for supported monthly pairs |
| OpenAI API | No native costs page preview | [Organization costs](https://developers.openai.com/api/reference/resources/admin/subresources/organization/subresources/usage/methods/costs) daily JSON. [Example](../../yawn/evaluation/multi95/example/openai.json) | Transient only. Cannot confirm account, invoice or forecast scope |
| Anthropic API | No native Analytics preview | [Claude Analytics cost](https://platform.claude.com/docs/en/manage-claude/usage-cost-analytics-api) daily JSON. [Example](../../yawn/evaluation/multi95/example/claude.json) | Transient only. No subscription, legacy report or invoice join |
| [ChatGPT Business and Enterprise](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform), Claude subscriptions | Separate billing | No new native pairing. Seat, plan and AI API charges can have different scopes | Keep subscription invoices separate |
| [Google Cloud Vertex AI and Gemini](https://docs.cloud.google.com/billing/docs/how-to/cost-table) | No native invoice join | Cost table filters, corrections and rounding can change the amount. Two renderings of that table do not independently control one another | Require independent evidence |
| Marketplace, reseller, mixed accounts | Separate review | Held outside the direct monthly profiles | No inferred combined total |

The [daily statement check](service-close.md) still requires itemized evidence. Existing XLSX and CSV Spending intake and PDF text hints remain separate. Never edit an export to remove credits or unknown columns. An unsupported profile is a reason to review the source, not evidence of a billing error.

## Getting the right files

- Ask the Microsoft billing administrator for the single original JSON invoice resource from the 2024-04-01 Get operation. Its account and profile paths must agree with the CSV identifiers. The invoice must be monthly, marked Due, with UTC midnight dates from day one through the inclusive final date. Require explicit zero prepayments, refunds and free credits, USD billed amount equal to subtotal, and subtotal plus tax equal to total and balance. The published API example itself has a partial period, prepayment and rebill. It should hold.
- Use [Azure cost details](https://learn.microsoft.com/en-us/azure/cost-management-billing/manage/download-azure-invoice-daily-usage-date) for one billing profile, subscription and meter category. Supply actual costs with invoice ID, bare account and profile IDs, daily dates (ISO or MM/DD/YYYY), Microsoft publisher, on-demand Usage and billing currency USD. Each observed meter must appear once per day. Original order and header case may vary. See [recognized columns](../../yawn/enterprise/azure_invoice.py). A full file with several subscriptions, missing meter-days, repeated meters, pricing adjustments, different resource subscriptions, or unmapped columns needs separate review. Do not split or remove rows to force agreement.
- For OpenAI and Claude, ask the administrator for a single ungrouped page covering 1–31 consecutive closed UTC days. Upload only the response, never credentials. OpenAI uses amount.value in USD. Claude Analytics uses [decimal cents](https://platform.claude.com/docs/en/manage-claude/usage-cost-analytics-api/projects-and-project-tags) converted exactly to USD. List prices are excluded. Claude commitments can have separate fees. A page can reflect filters, late reporting or earlier pages. Nothing is saved or applied to alerts.
- File limits are 200 KB for JSON and 1 MB for CSV with at most 500 rows. Unsigned user assertions never substitute for controls. A missing day, partial file or unsupported document needs source review. Neither provider invoice establishes AI-only coverage. No cross-provider sum is inferred.

## Engineering and operations

Apply migration 0014 after snapshotting. The nullable Azure register resides in the existing PostgreSQL BudgetWatch row with its tenant policies, workspace deletion and restore process. It retains up to 60 revisions per workspace including controls, account, profile, invoice and subscription identifiers, source hashes, dates, meter and row references and billed values. Original files are discarded. The owner submits one bounded file at a time and carries a signed projection for 15 minutes per form. Member, session, generation and role are rechecked under lock. One profile per workspace and one invoice per month. Revisions require the original scope and explicit confirmation. The latest version of each month can be exported subject to current permission. Changes compare adjacent calendar months with identical subscription, category and meter set. Historical projections never generate new budget events.

Prefer a forward fix. Reversing 0014 discards the new register. Recover matching code and database together, verify evidence and replay deletions before reopening. Run `bash enterprise/rehearse.sh` in the pinned disposable environment. See the [independent panel](../../yawn/evaluation/multi95/README.md), `python -m evaluation.multi95.verify`, `python -m enterprise test enterprise.test_providers` and the offline browser journey in `scripts/check_demo.py`.

The first synthetic run correctly evaluated 96 eligible pairs and held 496 of 504 ineligible pairs. Eight missing edge days were masked by another meter. After per-meter coverage checks all 600 passed. A separate targeted AI review found three contradictory provider or resource identifiers among 31 cases. The corrected replay passed all 31. Replays are regression evidence. No human completion, time savings, or real-world acceptance rate was measured.
