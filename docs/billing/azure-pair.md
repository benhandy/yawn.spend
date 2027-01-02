# Can these two Azure files be compared?

Run the commands in this guide from `yawn/`.

**A matching original pair remains unverified.** We tested the controls with fictional records. We found public Microsoft examples for individual inputs. None documented a common billing cycle, agreement, account, profile and invoice.

## Try it locally

Run `python3 ../demo.py`, open Cedar Research’s monthly review as owner, then choose **New review** if a month is already open. Use fictional files only.

1. Select a complete, closed USD MCA ActualCost CSV, or the original manifest and every part from one run. Include the original Microsoft Invoices Get JSON for the same profile. The [delivery limits](deliveries.md) include the invoice in the file count and byte budget.
2. Check the account, profile, invoice ID and inclusive UTC dates. A held selection stays in the current form for repair. Remove the wrong file, choose **Add files**, then review again. Clearing or replacing a selection leaves saved history alone. Browser file selection support is required for in-place repair. No server-side draft is saved.
3. A missing day can hide an offset even if amounts agree. Remove the invoice to examine eligible costs alone. The missing dates are the union across incomplete usage series. Check the original export filters. Never insert zeros, rename headers, strip adjustments or combine runs.
4. Compare the sum with the invoice subtotal before tax. Keep tax, balance, credits, payments and separate postings distinct. A difference is an observation. Agreement establishes neither completeness nor payment. Inspect **Source and classification** for file names and SHA-256 digests. Saving rechecks the submitted files against a signed preview. The downloaded TXT is a review record, without a detached digital signature.

## What the evidence supports

- Microsoft’s [MCA fields](https://learn.microsoft.com/en-us/azure/cost-management-billing/understand/mca-understand-your-usage), [invoice guide](https://learn.microsoft.com/en-us/azure/cost-management-billing/understand/mca-understand-your-invoice) and [Invoices Get contract](https://learn.microsoft.com/en-us/rest/api/billing/invoices/get-by-billing-account?view=rest-billing-2024-04-01) guide the subset. The API examples contain optional and unsupported shapes. No claim of general portal compatibility.
- The [FinOps Toolkit examples](https://github.com/microsoft/finops-toolkit/tree/3c92cd11be4ae70d58646f7bd84a82f8f89c6cd6/src/powershell/Tests/Unit/assets) include a September 2023 EA fixture. The ActualCost example has 11 rows across four accounts, USD 8.5450077867419368 including USD 3.25 in purchases. Its layout cannot establish pricing basis or invoice identity. The amortized example remains held for a possible duplicate. Neither supplies an MCA manifest.
- Six [Microsoft Billing examples](https://github.com/Azure/azure-rest-api-specs/tree/699b1cecd72ba8c3fb61586603b1225b0abfcb20/specification/billing/resource-manager/Microsoft.Billing/Billing/stable/2024-04-01/examples) are specification wrappers for January or February 2023. All six originals and six separately reserialized response bodies are held. Some list multiple invoices. The subscription example lacks required controls. The account example G123456789 spans February 1–15 at 17:32:28 UTC and includes rebilling. USD 33.99 subtotal plus 1 tax does not explain 7.53 total or 8.53 due. We cannot infer an adjustment or repair the example.
- Both repositories use MIT licensing. Replayers pin the upstream revisions and file digests. No example bytes are vendored here. The FOCUS sample collection also yielded no corresponding original MCA invoice. The search cannot establish that no public pair exists.

## Guardrails

A monthly Microsoft invoice must pass the [existing review controls](monthly-review.md). The billing path now requires a literal Microsoft.Billing segment. For Azure OpenAI usage, supplied provider namespaces must agree with Microsoft.CognitiveServices. The low-level ledger can retain raw label totals with a conflict flag. Workspace ingestion, comparisons and findings reject conflicts. Already saved resource hashes cannot reconstruct the original paths. Recheck the original export for historical assurance.

If both quantity and effective price are supplied for supported direct Azure usage, their integer-scaled product must reproduce the exact USD charge. A rounding discrepancy also holds. The row view shows positive measurements with recognized token, unit, request or hour labels. It never substitutes list price, normalizes dissimilar units, infers a cause or adds a second charge. Only the workspace monthly route stores these extra row details. Older rows remain readable. Charge fingerprints remain stable across added pricing columns, so a metadata-only change cannot replace identical charges. No migration. Stop writes and preserve the database before rollback. Earlier code may not understand the optional seventh row field.

## Reproduce the checks

From a checkout with enterprise dependencies, run the following. The last two commands download only pinned public fixtures on cache misses. Keep the directory outside the repository.

```sh
scratch=$(mktemp -d)
(cd evaluation/pair99 && shasum -a 256 -c frozen.sha256)
PYTHONPATH=. python3 evaluation/pair99/replay.py
python3 -m evaluation.pair99.measured "$scratch/fictional"
python3 -m evaluation.files97.originals "$scratch"
python3 -m evaluation.pair99.originals "$scratch"
```

The independently prepared AI panel agreed on 23/24 first decisions before and after. The exception expected a costs-only result despite a supplied invoice. The system refuses that pair, identifies March 12 and requires explicit removal of the invoice. The remaining costs sum to USD 139,500. Two additional probes initially passed an invalid profile namespace and a contradictory resource provider. Both now hold. PostgreSQL tests in `enterprise.test_pair` and `enterprise.test_story` cover these decisions, changed measurements, saved evidence and brief provenance. Browser tests exercise add, remove, retry, discard and correction.

A real compatibility claim needs a licensed, publisher-created fictional MCA delivery and its corresponding original invoice. Preserve original bytes and source terms, independently freeze the delivery inventory, scope, currency, pricing basis, signed charges, tax and adjustments, then replay both together. Keep the hold on any unexplained difference in identity or controls.
