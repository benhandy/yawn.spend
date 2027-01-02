# Offline review of larger cost exports

Run the commands in this guide from `yawn/`.

Open one original legacy AWS CUR, supported FOCUS usage or Azure MCA actual cost CSV. The analyzer recognizes a single uncompressed file up to **12,000 records and 4,000,000 bytes**. Keep one period, account and service as described in [the compatibility guide](browser-intake-update.md). Above 1 MB, each physical line must fit within 65,536 bytes. A single field with embedded newlines is unsupported. Original columns must match the provider reader. Do not split, round, reformat or delete charges.

Choose **Source rows**. For more than 1,000 records, select **Next** or enter the physical CSV row in **Go to row** and press Enter. Each page contains up to 200 original lines. The first record is row 2. The full evidence download includes every accepted row. For exports over 4,096 lines or 1 MB, print produces a summary with the original charge count, scope and check reference when available. Reopen those files from the original CSV. Saving sources and comparing periods are unavailable at this size. Invoice and budget checks remain subject to their usual independent requirements.

Standard tables still allow 500 rows. Paired, saved and compressed native sources keep the 4,096-row and 1 MB limits per file. Single-file allowances never apply to an invoice, workbook, gzip stream, service-detail pair or restored file. This is a local evaluation build. The [distribution hold](../browser-release.md) remains.

## Measured capacity

These are individual observations on an 8 GiB Apple M3 with macOS 14.6. Chromium 151 ran a new document for each scenario within one browser process. Times include browser automation. Import includes worker startup. Invoice time includes re-reading the cost CSV. Report time covers fetching the real full TXT download. The memory observation is the highest sampled resident size of an individual Chromium renderer during this scenario, including the page and testing instrumentation. It is sampled at approximately 125 ms intervals. It omits other processes, can miss peaks and can include memory retained from earlier scenarios.

| Synthetic input | Rows | CSV bytes | Import ms | Invoice ms | First source page ms | Jump to final row ms | Full TXT ms | Sampled renderer KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AWS legacy CUR | 10,000 | 1,959,197 | 3,166 | 812 | 31 | 18 | 52 | 434,416 |
| Azure MCA | 12,000 | 1,493,606 | 2,500 | 796 | 18 | 17 | 39 | 450,688 |
| FOCUS usage | 10,000 | 1,519,094 | 2,508 | unavailable | 30 | 17 | 39 | 482,176 |

The TXT files were 670,140, 730,809 and 729,780 bytes respectively. Every downloaded row number and amount was checked. AWS and FOCUS have alternating USD 23.999 and 24.001 charges. Their recorded totals are each USD 240,000. Only AWS has an invoice check here, higher by USD 2,400 before tax. Azure has 400 meters over 30 days, USD 180,000 in recorded cost, USD 189,000 before tax and USD 15,120 tax. The Chromium PDF was one page and retained the USD 9,000 difference. The three large flows also ran under Firefox and WebKit. Cross-engine timings depend on the device and workload.

Three **rejected** exports with 100,000, 500,000 and 1,000,000 generated rows reached the size check in 39, 31 and 40 ms. They measured 19,489,207, 97,844,807 and 195,789,307 bytes. Those times measure refusal before file reading. The browser did not ingest those rows. Python additionally exercised the exact 4,000,000-byte boundary, one byte beyond it, a duplicate on the last row, and a 12,001st record. The preceding 4,096-record path still has its own rejection tests.

The CSV parser now decodes through a text stream and only constructs a page of table cells at a time. The source bytes, encoded worker request, checked evidence and export still require memory proportional to file size. Browser engines have no hard memory quota here. Larger allowances need renewed testing of simultaneous copies, cancellation, replacement and download behavior. An oversized file must never yield a partial total.

## Reproduction

Use the [browser build prerequisites](on-device.md). The following runs use fictional exports only. The optional Chromium volume probe creates and removes one local CSV at a time, requiring approximately 200 MB of free temporary space.

```sh
python3 -B -m unittest browserdesk.test_engine browserdesk.test_revisions browserdesk.test_release browserdesk.test_verified_intake browserdesk.test_single_cost
python3 -B -m browserdesk.build --distribution
node browserdesk/scale.cjs reports/distribution.html chromium probe
node browserdesk/scale.cjs reports/distribution.html firefox
node browserdesk/scale.cjs reports/distribution.html webkit
```

The test computes controls with Python Decimal independently of the product's scaled-integer operations. It also exercises cancellation, a rejected replacement, narrow keyboard navigation, source paging and print contents. Chromium additionally performs automated accessibility checks. The optional DESK_SHOTS environment variable points to an existing scratch directory for the local Chromium screenshot and PDF. These tests cannot establish portal compatibility or supplier authenticity.

## Provider examples

The historical [provider study](../research/provider-study.md) uses fictional four-column tables. This separate replay checks public documentation examples against the local browser's actual ingestion path. The original documents stay outside the repository. Use the following local filenames for copies of the linked sources.

| Local file | Source and interpretation |
| --- | --- |
| openai-costs.html | [OpenAI Organization Costs](https://developers.openai.com/api/reference/resources/admin/subresources/organization/subresources/usage/methods/costs) contains two renderings of one ungrouped daily example. Each returns USD 0.054 on 17 December 2026. The reference list amount of USD 0.06 stays excluded. Neither a cent-denominated budget nor an invoice is available. The grouped response is held. |
| claude-costs.html | [Claude Usage and Cost Analytics](https://platform.claude.com/docs/en/manage-claude/usage-cost-analytics-api) includes a grouped, paginated usage example. It cannot establish daily monetary cost. Separate commitment fees may be absent from the analytics data. |
| aws-dataexports.html | [AWS Data Exports manifest](https://docs.aws.amazon.com/cur/latest/userguide/dataexports-manifest.html) documents membership and column metadata. The sample references a separate Parquet part. The manifest alone cannot establish cost. The team workflow has its own rules for supported CUR 2.0 GZIP CSV deliveries. |
| microsoft-invoice.json | [Microsoft's versioned Invoices Get example](https://raw.githubusercontent.com/Azure/azure-rest-api-specs/main/specification/billing/resource-manager/Microsoft.Billing/Billing/stable/2024-04-01/examples/invoicesGet.json) was tested both unchanged and as an exact response-body substring. The original is an example wrapper. The body contains rebilling, prepayment and a partial period. Neither can serve as this workflow's invoice. |
| microsoft-ea-v15.zip | [Microsoft FinOps toolkit v15 examples](https://github.com/microsoft/finops-toolkit/releases/download/v15/dataset-examples.zip) provide [structure examples](https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data). Verify the complete archive and all 11 member hashes. The EA Actual and FOCUS 1.0 files exceed this browser's limits. The MCA samples concern reservations. No monetary result is drawn from the toolkit. |

Run these commands after placing the original copies in a private directory. The Python script checks exact hashes for the original Microsoft files and selected documentation responses after removing HTML markup. The browser script replays the seven selected JSON documents, including the two views of the same invoice example. The synthetic CSV used to open the invoice picker is unrelated to that invoice. Both invoice inputs stop before comparison. An updated documentation block or archive must be independently reviewed before changing a pin.

```sh
python3 -B -m browserdesk.published_examples /path/to/private/examples
node browserdesk/published.cjs reports/distribution.html /path/to/private/examples
```

No matched, unmodified supplier-authored usage and invoice pair was available in these sources. The independent customer-evidence release gate remains open. Do not use raw customer data or connect a billing account for this test.
