# Point to the charges on an unfamiliar bill

Run `python3 dashboard.py --demo` and open Workspace on the local address shown in the terminal. Choose [the fictional April workbook](../examples/mapping/april.xlsx). All examples use the normal file picker.

1. Choose **Show the charges**. Compare the original excerpts with the suggested service lines. Choose **Billed value** on sheet 2 to include both lines across the repeated heading. Alternatively choose each endpoint. A single row can be both endpoints.
2. Select the receipt for AI-440 on sheet 3. The other receipt shows the same amount but belongs to AI-120. Choosing it stops the check. Use **Choose another receipt** to recover.
3. Check the figures. Inference and storage cost USD 800. A USD 20 credit and USD 39 tax bring new charges to USD 819. Add the opening USD 41 and subtract the applied USD 200 once to reach USD 660 due. Select **Payments subtracted** to locate its source. Select a source entry to read its role. The dispute remains open. The issuer must identify which charges it covers.
4. Choose **Open analysis** to see the largest individual service charge. **Review source & selections** returns to the evidence. Cancel preserves the accepted analysis. Replacing the file starts a fresh interpretation.

Also try the [short CSV](../examples/mapping/may.csv), [ambiguous prices](../examples/mapping/scale.csv) and [unclassified adjustment](../examples/mapping/extra.xlsx). In the price example a period could separate three decimal places or a group of thousands. Either convention balances. Use a known price or ask the issuer. The example does not establish which price is real.

For a separate test, compare [British pound rates](../examples/mapping/rates.csv) with [a rate error](../examples/mapping/rate-error.csv). Both have a printed total of GBP 74. The first passes. The second shows three units at GBP 9 with a GBP 24 line amount. A matching invoice total cannot clear a failed line extension. A supplier caption is only context, never a claim of ownership.

## What is checked

The normal reader and existing questions take priority. In the local Workspace, the optional review covers a single small unresolved attachment with recognizable service amounts and a printed control. Supported patterns include CSV and TSV records, values-only XLSX, bounded text, simple email and static HTML statements, and some structured JSON and JSONL. The viewer shows excerpts and coordinates, not a facsimile. Text positions count Unicode code points after the optional BOM. Delimited records report both logical row and starting line. JSON locations use ordinal fields and items. Worksheet locations use tab order and original cell addresses.

* [Workspace intake](../web/inbox/intake.js) keeps a reversible path in the current tab. [The viewer](../web/inbox/mapping.js) sends only choices alongside the original file. No client-entered prices or totals are accepted.
* [Grid](../evidence/map_grid.py) and [text](../evidence/map_text.py) readers extract source roles. [Selection replay](../evidence/mapping.py) binds the ordered decisions to the file bytes, parser version, roles and coordinates. The digest detects stale choices. It is not an authorization token. The server reconstructs every step, including acceptance.
* [Financial verification](../evidence/map_check.py) feeds all evidence through the shared ledger and integer settlement checks. Subtotals, invoice totals, tax, credits, account history and printed due have distinct roles. A selected subset cannot hide an omitted line. An allocated receipt corroborates or supplies a deduction once. An unrelated receipt requires a distinct explicit reference. Earlier disputes stay visible.
* A checked charge can exist without a checked balance. A verified calculation establishes arithmetic on the supplied records only. Confirm authenticity, contract prices, real payment status and disputed obligations separately. No payment, enforcement or saving follows from a check.

## Boundaries

Use this locally with documents you are allowed to view. Opening review explicitly returns source excerpts to this browser over loopback. Private text can be visible on screen. Do not share the screen with unauthorized parties. No reusable mapping, account access or remote parsing. Reload clears the session. Source coordinates and disclosed decisions do not prove real ownership.

Guided review is capped at 512,000 input bytes, 600 extracted entries and 180,000 excerpt characters. Larger files keep the existing import route. For unsupported files, request a single final values-only statement, with service descriptions, extended amounts, currency, itemized adjustments, invoice total and applied receipts naming the invoice. Complex layouts, multiple allocations, unclear signs, units or rates, unsupported formulas, images and scans may require a new export. The mapper cannot assign arbitrary meanings to unknown fields. Use an itemized usage export with model, provider, workflow, dates and rates for deeper attribution.

## Reproduce

```sh
python3 -m unittest discover -s tests -p 'test_map*.py'
# With the Chromium and PDF tools pinned in .github/workflows/offline.yml
bash scripts/verify.sh
```

The full verification runs against a Git archive of the current commit. Browser coverage includes touch, keyboard, four widths, correction, reversibility, session reset, a separate tab and interruption. The examples and assertions are synthetic and do not predict accuracy on customer documents.
