# Can finance reproduce a supplier month?

Run the commands in this guide from `yawn/`.

The local custody check compares the original files to three separate controls. It uses the isolated Team parser for cost and invoice arithmetic. It can also compare a separate, pinned register of expected charges, and regenerate each retained row from the originals for one review in a monthly owner export.

**Supplier assurance stays unverified.** No available public sample met the full matched-month requirement. Only fictional records and published examples were used. The workflow grants no approval to import customer data, pay an invoice or clear a financial hold. The Team workspace does not retain original uploads.

## Rehearse a year

Use the locked Team dependencies on the [supported local setup](../demo.md). Run from a clean checkout. All output is sensitive in principle. Do not write a register into the originals folder.

```sh
umask 077
scratch=$(mktemp -d)
python -m evaluation.enterprise_finance.registers "$scratch/year"
cd "$scratch/year" && pin=$(shasum -a 256 pins.json | cut -d' ' -f1) && cd -
python -m enterprise.custody series "$scratch/year" --pin "$pin"
```

The [independent register generator](../../yawn/evaluation/enterprise_finance/registers.py) uses integer tariffs and a separate Decimal reader. January through December 2025 cover two separate fictional organizations. Mosaic has 9,876 Azure records across 24 files, USD 58,657.38 before tax and USD 20,082.10 in direct AI. Harbor has 17,520 AWS records across 48 files, USD 115,532.40 before tax and USD 97,924.80 in direct AI. All 24 checks had zero residual. These are comparisons, separate from the signed-off finance workflow.

The example derives its own local pin for reproducibility. A real control needs an independently held copy or digest. A matching hash can detect drift only relative to that copy. It does not establish who prepared the register.

## Verify a month

1. Keep one original, closed USD month in a dedicated folder. Use [supported Azure MCA ActualCost or finalized AWS CUR inputs](financial-intake.md), every required part and manifest, and one original invoice response. AWS requires the named invoicing entity. Do not rename or edit evidence. The checker refuses links and unrelated files. Use a trusted private directory that stays unchanged during the run.
2. Keep the supplier delivery inventory, scope, query, export version, invoice authority and provenance in a separate local record up to 16 MB. Include acquisition timestamp, authorization and reference to the original controlled source. The program compares its bytes. A separate authority must evaluate the content and any access terms.
3. An authorized independent reviewer must confirm the inventory, origin, query filters, billed accounts, invoice issuer, treatment of taxes and adjustments and a separate calculation of each expected amount. Keep those expectations in a register up to 256 KB using the exact template below. Amounts are canonical signed USD decimal strings without redundant trailing fractional zeros. Preserve the integer count, full file names, byte lengths, SHA-256 values, dates and identifiers. Select the class `synthetic`, `public-example` or `supplier-claimed`. The last is a claim only. Bind the separate provenance digest and confirm each check only if supported.
4. Protect the reviewed register independently from the originals. Keep its SHA-256 digest under separate control before running verification. Never measure a suspect register to supply its own trusted pin.
5. For a retained comparison, download Monthly records as owner. Supply the workspace and saved review numbers from the expected scope. A record digest is sensitive and must remain private.

```sh
python -m enterprise.custody draft "$ORIGINALS" > "$PRIVATE/unreviewed.json"
python -m enterprise.custody check "$ORIGINALS" \
  --register "$REGISTER" --provenance "$PROVENANCE" --pin "$APPROVED_SHA256" \
  --records "$OWNER_ZIP" --workspace 3 --review 7
```

The draft shows observed evidence and explicitly unconfirmed fields. It is unsuitable as independent evidence. Without the three archive options the receipt omits a retained review comparison. Without the three register options it reports arithmetic only. Each supplied option group must be complete.

For `series`, use a root containing only `pins.json` mapping each folder name to the register digest and 12 consecutive folders per provider named `AWS-YYYY-MM` or `Azure-YYYY-MM`. Each contains only `originals/`, `register.json` and `provenance.json`. Independently pin the top-level control. A change in account, profile, issuer, source class or interpretation version requires separate review. Repeated invoice references and missing periods hold the series. Signed discrepancies stay separate even when they sum to zero.

## Interpret the result

| Exit | Meaning | Next step |
|---|---|---|
| 0 | For check and series, arithmetic agrees with the supplied register, including any requested archive comparison. For draft, template created. | Verify supplier authenticity and completeness separately. |
| 2 | Input, scope, custody, resource limit or retained evidence failure. No partial series accepted. | Recover a complete, stable delivery. Inspect supported files through monthly preview for detailed parser feedback. |
| 3 | At least one unexplained pretax residual. | Open an investigation. Positive means the invoice exceeds recorded cost. |
| 4 | Arithmetic agrees without a separately checked register. | Obtain the independent register and its pin. |

The owner ZIP comparison accepts the ordinary local monthly format. It verifies the selected review, workspace, individual source and invoice digests, report facts, month, calculated totals, and the SHA-256 of every normalized row in order. Export headers and rows are checked against their manifest entries. A changed row fails even if someone recomputes the ZIP inventory. Browser transport order, previous-comparison pointer and check version marker are excluded. Other reviews, decisions, approval status and whether issued reports remain current require separate live checks. No archive files are extracted. Existing local accounts, the operating system and storage remain trusted.

## Public evidence search and limits

Reviewed 30 December 2026 UTC. The [pinned original examples](../../yawn/browserdesk/published_examples.py) and [replay procedure](../analyzer/browser-scale.md) identify the files and exact hashes. Public materials remain with their publishers under the original terms. No external sample or redistribution rights are bundled. Only synthetic inputs are generated here.

- Microsoft describes the [FinOps toolkit examples](https://github.com/microsoft/finops-toolkit/blob/dev/docs-mslearn/toolkit/open-data.md) as demonstrations of structure. The [Invoices Get example](https://learn.microsoft.com/en-us/rest/api/billing/invoices/get-by-billing-account?view=rest-billing-2024-04-01) includes separate adjustment concerns. Neither establishes a corresponding complete MCA delivery.
- An [AWS manifest](https://docs.aws.amazon.com/cur/latest/userguide/dataexports-manifest.html) enumerates query results. [ListInvoiceSummaries](https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/API_invoicing_ListInvoiceSummaries.html) provides summary fields separately. The public specifications do not supply this matched execution and buyer invoice.
- [Google Cloud's cost table](https://docs.cloud.google.com/billing/docs/how-to/cost-table) depends on selected columns, grouping and filters. [BigQuery examples](https://docs.cloud.google.com/billing/docs/how-to/bq-examples) show distinct invoice and usage months and nested credits. General Google Cloud billing stays outside the Team close.
- [OpenAI costs](https://developers.openai.com/api/reference/resources/admin/subresources/organization/subresources/usage/methods/costs) and [Claude analytics](https://platform.claude.com/docs/en/manage-claude/usage-cost-analytics-api) demonstrate API shapes. A usage sample or daily cost page does not establish an invoice. Use only the bounded [provider review](provider-review.md).
- The [FOCUS invoice reconciliation guide](https://focus.finops.org/docs/specification/v1-5/features/invoice-reconciliation/) distinguishes invoice detail from granular charges. Scope, charge type and lineage matter even when a total agrees. Use the separate [line comparison](focus-check.md) for the supported FOCUS projection. This custody workflow does not infer a native invoice from FOCUS, Parquet, spreadsheet, payment, screenshot or PDF.

No listed source supplied an independently matched original delivery, query and invoice. A new supplier claim must pass this process with authorized unmodified evidence and independent scope review. Escalate any unsupported interpretation without editing the files or weakening a hold.
