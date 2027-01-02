# Review an original billing delivery

Run the commands in this guide from `yawn/`.

Start the disposable workspace with `python3 ../demo.py`. Choose Cedar Research owner, then **Budget → Monthly review · Azure or AWS**. Only use fictional data. For one file, try the AWS ZIP link directly in the workspace. For a complete synthetic exercise run the following from the checkout.

```sh
python3 -m evaluation.files97.examples /tmp/yawn-examples
```

1. Select manifest.json, part0.csv.gz and part1.csv.gz together. Read which file is missing. Select those three again with part2.csv.gz. The original headings and compressed data stay intact.
2. Preview April. Direct Azure OpenAI usage totals USD 180,000. The USD 6,000 for Storage has no proven AI allocation. Investigate the USD 3,000 for Operations. Save and open the first contributing row of the Storage group. Combined row 32 is CSV row 2 in part1.
3. Optionally compare the [independently supplied invoice response](../../yawn/evaluation/multi95/example/azure.json). The USD 189,000 sum agrees before tax. Tax brings the invoice to USD 204,120. This cannot prove payment or completeness. Download the current brief.
4. Import may.csv.gz. Compare 31 days with 30 and open April again. For a correction, select **all four files inside revision**. The change in direct AI drops from +6,500 to +6,400. Repeat the invoice check for the corrected month. No saved forecast changes.
5. For AWS, select cedar-Manifest.json and the two cedar ZIPs. Use [this invoice](../../yawn/evaluation/invoice94/example/invoice.json). Add a different provider separately. Never combine runs, edit headers or delete rows to clear a hold.

## Evidence by capability

Levels measure evidence for the specific route. 0 unsupported, 1 documented, 2 synthetic verification, 3 verified unmodified publisher example, 4 representative workflows with multiple originals, 5 observed authorized customer use. A publisher unit test demonstrates a layout, not a portal download. **No original portal delivery or customer invoice pair has been verified.** These columns refer to this monthly review. Other workflows and their different controls are described in [the billing guide](provider-review.md).

| Input | Before at 340cb83 | Recognize | Extract | Report cost | Label AI | Listed parts | Invoice check | Forecast | Return |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Azure MCA plain CSV, AWS legacy CUR plain CSV | 2 single CSV | 2 | 2 | 2 | 2 | 0 | 2 | 0 | 2 |
| Same profiles, single GZIP or single-CSV ZIP | 0 | 2 | 2 | 2 | 2 | 0 | 2 | 0 | 2 |
| Azure ActualCost manifest + plain or GZIP CSV | 1 | 2 | 2 | 2 | 2 | 2 | 2 | 0 | 2 |
| Legacy CUR manifest + GZIP or ZIP CSV | 1 | 2 | 2 | 2 | 2 | 2 | 2 | 0 | 2 |
| Legacy EA 55-field Cost, plain CSV | rejected | 3 | 3 | 3 | 0 | 0 | 0 | 0 | 0 |
| Invoice API JSON / JSON.gz | 2 / 0 | 2 | 2 | 2 | 0 | 0 | 2 | 0 | 2 |
| [CUR 2.0 projection with execution manifest](financial-intake.md) | documented | 2 | 2 | 2 | 2 | 2 | 2 | 0 | 2 |
| FOCUS partitions, Google Cloud | documented | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Direct API costs and seat subscriptions | separate routes | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

Largest verified sizes differ by profile. The scale ladder uses Azure MCA GZIP only. The seeded multipart reviews each have 90 charges, three Azure files or two AWS files. The EA acceptance has eleven records. Do not project a single result onto other formats or providers.

### Unmodified publisher examples

Retrieved 2026-12-25 from [Microsoft FinOps Toolkit unit assets at 3c92cd11](https://github.com/microsoft/finops-toolkit/tree/3c92cd11be4ae70d58646f7bd84a82f8f89c6cd6/src/powershell/Tests/Unit/assets) under the [project license](https://github.com/microsoft/finops-toolkit/blob/3c92cd11be4ae70d58646f7bd84a82f8f89c6cd6/LICENSE). No publisher records redistributed. The [opt-in verifier](../../yawn/evaluation/files97/originals.py) pins full SHA-256 values, checks each input before use and independently sums Cost using Decimal. With enterprise dependencies, run `python -m evaluation.files97.originals /tmp/yawn-examples` after generating the examples. Fetches only missing fixtures.

| Original file | Bytes | Before | After |
|---|---:|---|---|
| EA_ActualCost_Small.csv | 11,535 | Unknown schema | September 2023, four subscriptions, USD 8.5450077867419368 across 11 rows, including 3.25 recurring reservation purchase |
| EA_AmortizedCost_Small.csv | 32,775 | Unknown schema | Held. Rows 9 and 24 share meter, subscription, resource and date with no distinct posting ID. No partial sum issued. |

This legacy EA layout uses Cost, unlike [current EA definitions](https://learn.microsoft.com/en-us/azure/cost-management-billing/dataset-schema/cost-usage-details-ea). File names cannot identify cost basis. Display observation only. No direct AI classification, matching, correction or trend on that basis. Require positive or zero USD decimal tokens through 28 places, unchanged headers, enrollment/profile agreement, known usage or a specific recurring reservation purchase. The normal trillionth-unit contract is unchanged elsewhere. The earlier [structure-only examples](full-bill.md) and [anonymized, mixed-origin FOCUS corpus](https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data/tree/adbdd17a132984d6e8583c149c236d2199c3f5bc/FOCUS-1.0) were excluded from new financial scoring.

### What a download can establish

- [Azure Cost Management](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-improved-exports) partitions exports by size, up to 1 GB uncompressed per part. This exceeds our envelope. The supported manifestVersion is 2024-04-01. Match configured export, billing account or profile, date folder, run ID, name, CSV compression, stored bytes and data row counts per blob and overall. Use full calendar dates including the final day. A different byte-count convention, other scope, schema or dataset requires separate verification. The published manifest example concerns a different dataset. [MCA fields](https://learn.microsoft.com/en-us/azure/cost-management-billing/dataset-schema/cost-usage-details-mca) must satisfy the [billing controls](full-bill.md).
- [AWS legacy CUR](https://docs.aws.amazon.com/cur/latest/userguide/understanding-report-versions.html) can deliver new assemblies or overwrite previous reports. Require one report name, assembly ID, billing period with exclusive end at UTC midnight, numbered CSV keys in one monthly folder and consistent compression. Match assembly folder when present, payer and column declarations when supplied. Preserve separate usage accounts. Report keys give neither authoritative charge counts nor file checksums. [CUR 2.0 Data Exports](https://docs.aws.amazon.com/cur/latest/userguide/dataexports-export-delivery.html) use a different delivery structure. Never relabel them as legacy CUR.
- [Google Cloud cost table](https://docs.cloud.google.com/billing/docs/how-to/cost-table) includes filtered and grouped invoice views, credits and adjustments. Do not map a grouped service label to Gemini or Vertex AI usage. [OpenAI usage exports](https://help.openai.com/en/articles/20001072-exporting-monthly-usage-details-from-the-api-usage-dashboard), [ChatGPT billing](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform) and [Claude console reports](https://support.claude.com/en/articles/9534590-cost-and-usage-reporting-in-the-claude-console) do not establish a shared account, period or settlement. Keep [API cost previews](provider-review.md), [single-service FOCUS](native-billing.md), PDF hints and spreadsheet workflows separate. No reliable typical file sizes or original multipart samples established for these products.
- Parquet is worth a separate adapter. [Apache Arrow](https://arrow.apache.org/docs/python/parquet/parquet.html) offers batch reads and decimal types, but row groups, dictionary expansion and native memory need independent budgets. Require bounded footer and schema handling, supported Decimal scale and UTC semantics, no float conversion, no implicit flattening, offline wheels on supported systems and a verified dataset with controls before enabling it. No new native runtime dependency in the team demo.

## Engineering decision and release limits

Keep one synchronous cost reader and a single private temporary upload. A browser selection is one length-delimited Blob with original leaves and byte lengths. No browser decompression. With scripting disabled, use a single file. A bounded child streams per-file data, checks headers and scope across parts, detects repeated source identities globally and holds the entire run on failure. The index uses combined record numbers and per-file ranges. The source digest of each original and any manifest is retained. ZIP supports one stored or Deflate CSV, including an optional path, no extra entries, nesting, encryption, spanning, ZIP64 or archive comments. GZIP accepts one stream. CRC and SHA-256 protect consistency, never origin. A matching name, size and row count cannot rule out a same-shape substitution. Always confirm run provenance with the issuer.

Local cap per submission including framing is 160 MB. Allow 32 parts plus a 1 MB manifest, 768 MB expanded total, 320 MB per ZIP member, a per-part ceiling of the larger of 1 MB or 500× input size, 1,000,000 single-line rows, 256 fields, 1,000 groups, 28 MB encoded evidence, 256 MiB parser budget, 80 CPU and 105 elapsed seconds per local parse. First binding constraint holds. Shared rehearsals keep the previous smaller budgets. JSON invoice controls stay separate at 200 KB both before and after expansion. Preview cancellation aborts the browser request. The bounded server check can finish and occupy the slot. Cancellation cannot commit a preview. Retry by selecting the whole run again. A connection lost during explicit save requires reopening history before retrying.

One owner at a time per process. Confirming reprocesses the same selection and checks signed identity, generation, membership and digest under the workspace lock. New manifest required after a manifested review. Run IDs and superseded financial fingerprints cannot be recycled. Historical evidence persists under the existing forced row policies. One series per provider and month, 60 revisions and 96 MB of evidence pages per local workspace, 32 MB in shared rehearsal. Filenames and ZIP member paths are now member-visible and included in downloads. Keep names non-sensitive. Raw uploads normally close with the request. Process crashes still need operator cleanup. Include deletion receipts, encrypted backups and quota checks in any restoration. Monthly costs stay separate from the daily budget, warning stream and issued forecasts.

See the [financial intake measurements](financial-intake.md) and apply the application migrations for the current checkout. Rehearse with `YAWN_SCALE_RESTORE=1 bash enterprise/rehearse.sh`. Back up before enabling writes. For rollback stop intake, keep the database and move to a compatible reader or forward fix. Older application code cannot safely interpret EA and multipart summaries. Never route historical results through the old reader or roll back past pending erasures. Refresh any open previews. Before hosting, replace synchronous reprocessing with bounded durable jobs, enforce cross-process quotas, test per-tenant temporary cleanup and rehearse sustained high-entropy evidence. No live integration or hosting claim.

## Reproduce

Use `python -m evaluation.files97.verify`, `python -m evaluation.files97.scale /tmp/yawn-examples` and the existing enterprise verification environment. Use `DELIVERY=/tmp/yawn-examples node enterprise/full_check.cjs http://127.0.0.1:PORT/demo/` only against a fresh disposable demo. Restart the same demo and repeat with FULL_RESTART=1 to exercise erasure. The [independent evaluation](../../yawn/evaluation/files97/README.md) is synthetic. Retain the original checks separately.
