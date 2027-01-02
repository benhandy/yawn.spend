# From a cost export to a service check

Run the commands in this guide from `yawn/`.

## Evidence boundary and release contract

Baseline 323045c. Budget requires date/scope/unit/amount. Spending requires four different fields and a printed Total for close. The owner then supplies two twelve-column evidence files to Check against bill, four file selections in all. A cloud cost report alone is never an independent statement. Preserve two separately obtained sources. Compare only USD usage charges for matching explicit identities and completed UTC days. Keep prior controls, approvals and exact daily cent precision. Retain the raw file hash and source coordinates, never unselected tags or the original export.

The blind panel was sealed before adapter development at SHA-256 `0b5431e3166dd981b5fbd10d60c31be0eba077d9ec922f32df1d4033a2e7d8eb`. Score every case, including holds. No false accepts or rounding. Measure manual steps separately from synthetic machine timings.

## Compatibility decisions

| Source | What the published fields support | Boundary for Budget |
|---|---|---|
| [AWS legacy CUR](https://docs.aws.amazon.com/cur/latest/userguide/Lineitem-columns.html) including Bedrock | [Payer and billing period](https://docs.aws.amazon.com/cur/latest/userguide/billing-columns.html), usage account, product, currency, exclusive UTC interval, Usage unblended cost and [line reference](https://docs.aws.amazon.com/cur/latest/userguide/identity-columns.html) | Target decompressed slash-header CSV. One complete export, no stacking partitions. No CUR 2.0, net rates, reservation or Savings Plan attribution. |
| [FOCUS 1.0](https://focus.finops.org/focus-specification/v1-0/) including [Azure FOCUS](https://learn.microsoft.com/en-us/azure/cost-management-billing/dataset-schema/cost-usage-details-focus) | Provider, billing account, subaccount, service, billing currency, billing and charge intervals, BilledCost | Target CSV with explicit UTC boundaries and Usage only. Ignore alternate price measures. Never treat EffectiveCost as BilledCost. A service can include non-AI resources. |
| [Azure MCA](https://learn.microsoft.com/en-us/azure/cost-management-billing/dataset-schema/cost-usage-details-mca) | Billing currency and cost before credits and tax, usage or purchase date | Existing [cost profile](../analyzer/export-profiles.md) only. Date alone cannot prove a closed UTC interval or distinguish amortization. Request a compatible FOCUS extract. |
| [OpenAI API](https://help.openai.com/en/articles/8554956-understanding-the-usage-dashboard) | Activity export, separate costs | A token count is not a USD charge. No verified stable native CSV contract for this check. |
| [ChatGPT Business and Enterprise](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform) | Workspace billing separate from API charges | Keep seats, prepaid pools and subscriptions separate. No inference from a payment or PDF. |
| [Claude Console](https://support.claude.com/en/articles/9534590-cost-and-usage-reporting-in-the-claude-console) | Cost and activity reports, [API](https://platform.claude.com/docs/en/build-with-claude/usage-cost-api) | API responses do not establish CSV units or complete service intervals. No direct subscription, token or native Console support. |
| [Google Cloud including Gemini](https://docs.cloud.google.com/billing/docs/how-to/cost-table) | Invoice-month cost table CSV, separate [BigQuery exports](https://cloud.google.com/billing/docs/how-to/export-data-bigquery) | Aggregates, nested credits and invoice month cannot establish consecutive UTC service days. No direct profile. |

Specifications establish field meaning. Synthetic projections of documented columns cannot establish compatibility with every vendor download, completeness, origin or actual customer performance.

## Try both sides

Run `python3 ../demo.py` in a clean checkout. Use fictional data only. Select Cedar Research as owner. Starting over in a separate checkout preserves other exercises.

1. Under Budget choose **Start with an AWS CUR or FOCUS export**. Download the two fictional examples on that screen. Review [cur.csv](../../yawn/evaluation/native93/example/cur.csv), inspect the account IDs and enter an approved budget of 250000. Confirm the 30 complete days. The monitor records USD 240,000. [focus.csv](../../yawn/evaluation/native93/example/focus.csv) illustrates a different service for a separate fresh workspace.
2. In Spending upload [statement.csv](../../yawn/evaluation/native93/example/statement.csv). Check the printed USD 242,400 against its detail and confirm scope. Save the period.
3. Choose Budget → Check against bill. The owner sees a preview without re-uploading either file. Verify independence and matching terms, save and download the brief. Sign out, choose Cedar's reviewer and follow April 24 to row 25 of both exports. The USD 8,000 reported cost and USD 10,400 billed leave USD 2,400 unexplained. Ask for itemization and rate details.
4. A fresh historical import has no earlier forecast. For a live sequence in the local simulator, accept a consecutive prefix of closed days, then update with the full month after close. Corrections require review and reopen the check. Archive only after reviewing and exporting. The next full export can identify a returning scope. The new approved budget must still be supplied. The existing Spending series requires equal durations. Never trim unequal months.

## What qualifies

The two **cost** readers implement documented field subsets. See [exact headings and metadata allowlists](../../yawn/enterprise/native_cost.py). Use a decompressed UTF-8 comma CSV with optional BOM, one header, up to 256 columns, 500 single-line records and 1 MB. Order is free. No aliases or saved guesses. One calendar month with explicit UTC timestamps ending in Z. Each interval must fit a single day. Every day from the first through the cutoff must appear. This does not prove every interval or partition was delivered. Check filters and completeness independently.

- AWS requires twelve-digit payer and usage IDs and distinct line references. Net and unblended amounts must agree when both are present. FOCUS uses a subaccount and distinguishes otherwise identical lines by explicit resource, SKU, price and region keys. Ambiguous repeats hold. Tags and optional price columns do not become evidence of separate postings. Empty FOCUS commitment fields are permitted. Populated commitment fields hold.
- One account, payer, provider and service. The Budget label is `usageAccount / provider/payer/service`, up to 72 characters in the existing restricted alphabet. Longer IDs, multiple projects, broader schemas, alternate encodings, ambiguous dates, unverified columns, localized amounts and non-USD sources can require a different original report. No automatic currency conversion. Use the regular supported Spending CSV/XLSX route for other eligible bills. Never force an incompatible document through a mapping.
- Daily sums use integer trillionths, then must fit the existing USD budget exactly to cents. No rounding. No combining snapshots. A report through yesterday can inform monitoring. Only a completed month can close. No scheduled native polling. Existing scheduled formats are unchanged.
- The **statement** is an independent yawn.spend interchange contract, not a native AWS invoice format. Require the [service detail header](service-close.md), a distinct document and source line IDs, matching account and scope, the exact provider name and an issuer-supplied final control line like `,,,,,,USD,,,Total,,242400`. The final value must match the detailed charges. Never calculate a missing printed control or derive a statement from a cost report. The existing four-column statement path still requires supplementary bill evidence. Keep identified and unidentified statement series separate.
- The check compares submitted costs against stated service charges. Neither the printed control nor a file digest verifies authenticity, independent origin, discount treatment or payment. In particular, FOCUS BilledCost is a reported charge. A second rendering of the same ledger is not independent evidence. Do not approve if the rate basis differs.

## Lifecycle and verification

Cost parsing uses a bounded child process. The browser returns a session-bound signed preview for up to 15 minutes. No raw cost file is stored. The accepted budget event retains the mapped identity, source references, UTC intervals, reported amounts and file/schema digests. Spending uses its existing encrypted intake and retains the normalized statement detail and original digest in revision data. Close derives daily references server-side. Both the daily projection and original cost rows appear in the brief. Reviewers cannot save or override either side. Existing permissions govern downloads.

No database migration. The new optional JSON fields are covered by the same workspace policies, erasure and recovery inventory. Before rolling back, stop writers and preserve a verified snapshot. Restore matching code and data with deletion replay and financial verification. Older readers may lose the new source restrictions on subsequent edits. Prefer forward fixes.

Run `python -m evaluation.native93.verify`, `python -m evaluation.close92.verify`, `python -m enterprise test enterprise.test_native enterprise.test_close_review` in the PostgreSQL test environment, and `python3 scripts/check_demo.py` for disposable browser journeys. See [evaluation notes](../../yawn/evaluation/native93/README.md).

For an original AWS invoice JSON with a finalized CUR, see [monthly invoice review](invoice-review.md). The daily check still requires itemized evidence.
