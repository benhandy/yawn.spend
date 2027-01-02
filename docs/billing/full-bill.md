# Review a whole cloud cost file

Run the commands in this guide from `yawn/`.

Start a disposable workspace with `python3 ../demo.py`. As Cedar Research owner open **Budget → Monthly review · Azure or AWS**. Use fictional files only. Leave the services together. Select the [Azure April export](../../yawn/evaluation/full96/example/azure-full.csv), preview, check scope and save. Optionally attach the independent [April invoice](../../yawn/evaluation/multi95/example/azure.json). Try [AWS](../../yawn/evaluation/full96/example/aws-full.csv) with [its invoice](../../yawn/evaluation/invoice94/example/invoice.json). No keys, hand-built statement, service splitting or column mapping in these examples.

### Why this matters

The original Azure exercise showed $180,000 in direct usage against $189,000 before tax. The fictional full file adds $6,000 of Storage and $3,000 of Operations. Those rows close the numerical gap. The $3,000 remains unclassified. A controller can now ask about Operations instead of investigating the entire $9,000 as unexplained AI charges.

The [May file](../../yawn/evaluation/full96/example/may.csv) shows $6,500 more direct AI usage over 31 days versus 30. Submit [corrected April](../../yawn/evaluation/full96/example/corrected.csv) and confirm the replacement. May now shows $6,400 more. Check the corrected file against an independent invoice again. Reopening the same bill in a different workflow never adds the two totals together.

## Compressed and split reports

See [Review an original billing delivery](deliveries.md) for the current size limits, multipart checks, EA observations and operator guidance. The remainder of this page records the PR 96 baseline and financial rules.

## PR 96 compatibility and limits

| Product | PR 95 | Complete-file route | Invoice and forecast |
|---|---|---|---|
| Azure MCA actual costs | One subscription and meter category | Multiple first-party services, subscriptions, meters and distinct resources. One account, profile and invoice. | Optional original Invoices Get JSON under [existing controls](provider-review.md). No forecast join. |
| Legacy AWS CUR | One product and usage account | Multiple products and linked accounts. Distinct line IDs, one payer and invoice. | Optional [ListInvoiceSummaries](invoice-review.md) for the same single account. Existing single-service forecast check unchanged. |
| FOCUS, Azure EA, Google Cloud, direct API and subscription products | Other workflows or unsupported | No new full-file support | See [provider matrix](provider-review.md) and [native profiles](native-billing.md). No changes to eligibility. |

One closed calendar month, one uncompressed UTF-8 comma CSV, USD and unchanged supported headers. The local team demo permits 160 MB, 100,000 single-line records, 256 columns, 1,000 groups and an 8 MB encoded evidence index, whichever binds first. Not every file below the byte limit fits. Shared and bounded WSGI rehearsals retain their smaller transport limits. No ZIP, multipart stitching, provision for arbitrary columns, automatic currency conversion or OCR. Other import endpoints keep their limits. Legacy daily workflows still require their original inputs. Do not delete rows to clear a hold.

**Reported only.** A source file can be useful even without API access. Choose the actual-cost export. An invoice ID must already be present. The reader cannot prove export settings, actual versus amortized selection where schemas overlap, origin, delivery of every partition or all usage within a day. Inspect these with the billing administrator. Missing days in any subscription/service/meter or AWS account/product block comparison but remain visible. Multiple AWS usage accounts and separate postings also block it. Only eligible sources with matching independent invoice controls receive a pretax difference. No observations generate daily usage, forecast updates, alerts, payments, tax allocations or savings claims.

**Exact accounting.** Every accepted row has one account, service, kind, disposition and amount. The signed sum of direct usage, infrastructure, unclassified usage and separate postings equals the signed sum of submitted values. This can include refunds, tax or fees and is not necessarily invoice expenditure. Eligible ordinary rows use costInBillingCurrency or UnblendedCost. Recognized marketplace lines, credits, refunds, purchases, commitments, fees, alternate net pricing and tax are separate where the required identifying fields, dates and signs exist. Unknown financial fields, missing controls, conflicting identifiers, ambiguous duplicates, mixed scopes and unsupported signs hold the file. See [reader](../../yawn/enterprise/full_bill.py) and [rules](../../yawn/enterprise/service_rules.py) for exact boundaries.

**Classification registry 1.** The stored version and original classification apply to each saved revision. Use only exact product labels on first-party, unadjusted Usage. Azure OpenAI and AmazonBedrock are direct labels. Storage, Virtual Machines, AmazonS3 and AmazonEC2 describe infrastructure without allocating its purpose. All other ordinary labels are unclassified, including anything with suggestive keywords. These are narrow schema-based assumptions tested with fictional labels. They do not establish that a service always appears under that label. Check consumed service and resource namespace where present. No user confirmation upgrades a classification to issuer evidence.

## Source evidence and evaluation

- [Microsoft MCA field definitions](https://learn.microsoft.com/en-us/azure/cost-management-billing/dataset-schema/cost-usage-details-mca), [Foundry cost analysis](https://learn.microsoft.com/en-us/azure/foundry/how-to/analyze-costs-cost-management), [Microsoft billing controls](https://learn.microsoft.com/en-us/rest/api/billing/invoices/get?view=rest-billing-2024-04-01). Download actual costs, not amortized allocations. One row per meter and subscription per day unless resource paths distinguish them.
- [AWS CUR product and column variability](https://docs.aws.amazon.com/cur/latest/userguide/troubleshooting-cur.html), [line identity](https://docs.aws.amazon.com/cur/latest/userguide/identity-columns.html), [line item types](https://docs.aws.amazon.com/cur/latest/userguide/Lineitem-columns.html). Reissued line IDs are not stable across deliveries.
- [Microsoft FinOps Toolkit examples](https://github.com/microsoft/finops-toolkit/releases/tag/v15) · dataset-examples.zip SHA-256 d7769d9e759b5968a68affcb364235ad938a705168c546ab86cad5bbb27ff607. The unmodified EA Actual and FOCUS 1.0 files (141,330,529 and 204,354,862 bytes) both exceed the previous file limit. Neither is a supported MCA invoice pair. Microsoft describes them as [structure examples](https://github.com/microsoft/finops-toolkit/blob/dev/docs-mslearn/toolkit/open-data.md), so we used them for compatibility checks only. No example is redistributed. No original in-scope customer or portal download was validated.
- [Frozen evaluation](../../yawn/evaluation/full96/README.md). Run `python -m evaluation.full96.verify`, `python -m evaluation.full96.scale` and `python -m enterprise test enterprise.test_full` in the disposable development environment. Synthetic technical coverage cannot establish customer completion or time savings.

## Lifecycle

Migration 0015 adds CostReview under the existing watch, with forced PostgreSQL row policies. Apply grants after migrating. The owner-only multipart handler uses a request-scoped temporary upload. The isolated child reads a seekable descriptor, with 18 CPU seconds, a 25-second deadline and the existing memory ceiling. One local multipart request can run at once per process. A 15-minute signed form binds revision, workspace generation, seat, session and source digest. The browser resubmits the same original on confirmation for a second independent parse. With scripting disabled, reselect that file. Interrupted previews never commit. No persisted upload queue.

Saved summaries, exact amounts, identifiers, source hashes, compressed 250-row pages and hashed Azure resource paths are member-visible. No raw file is retained by the application after normal request cleanup. Source identifiers and hashes can remain sensitive. Authorized members export only current results. Corrections require matching account, invoice, service, posting and day multiplicities, including Azure meter and resource fingerprints. An old invoice check does not carry forward. One series per provider and month in each workspace. Register limit 60 revisions and 32 MB of encoded pages per workspace. Inventory and deletion include review rows. Rehearse encrypted restore with `bash enterprise/rehearse.sh`. Take a verified snapshot before migration, prefer a forward fix and replay deletions during recovery. Reversing 0015 discards the new reviews.

Before hosting, verify representative downloads, durable quotas, worker scheduling, temporary file cleanup after hard exits, backup growth and recovery at scale. The rehearsal archive still has its 64 MiB ceiling. Do not use this demo for private data.
