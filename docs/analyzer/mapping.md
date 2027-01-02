# Point to the charges on an unfamiliar bill

Run the commands in this guide from `yawn/`.

Run `python3 dashboard.py --demo` and open Workspace on the local address shown in the terminal. Choose [the fictional April workbook](../../yawn/examples/mapping/april.xlsx). All examples use the normal file picker.

1. Choose **Show the charges**. Compare the original excerpts with the suggested service lines. Choose **Billed value** on sheet 2 to include both lines across the repeated heading. Alternatively choose each endpoint. A single row can be both endpoints.
2. Select the receipt for AI-440 on sheet 3. The other receipt shows the same amount but belongs to AI-120. Choosing it stops the check. Use **Choose another receipt** to recover.
3. Check the figures. Inference and storage cost USD 800. A USD 20 credit and USD 39 tax bring new charges to USD 819. Add the opening USD 41 and subtract the applied USD 200 once to reach USD 660 due. Select **Payments subtracted** to locate its source. Select a source entry to read its role. The dispute remains open. The issuer must identify which charges it covers.
4. Choose **Open analysis** to see the largest individual service charge. **Review source & selections** returns to the evidence. Cancel preserves the accepted analysis. Replacing the file starts a fresh interpretation.

Also try the [short CSV](../../yawn/examples/mapping/may.csv), [ambiguous prices](../../yawn/examples/mapping/scale.csv) and [unclassified adjustment](../../yawn/examples/mapping/extra.xlsx). In the price example a period could separate three decimal places or a group of thousands. Either convention balances. Use a known price or ask the issuer. The example does not establish which price is real.

For a separate test, compare [British pound rates](../../yawn/examples/mapping/rates.csv) with [a rate error](../../yawn/examples/mapping/rate-error.csv). Both have a printed total of GBP 74. The first passes. The second shows three units at GBP 9 with a GBP 24 line amount. A matching invoice total cannot clear a failed line extension. A supplier caption is only context, never a claim of ownership.

## When a column name is unfamiliar

Open [June](../../yawn/examples/mapping/june.xlsx) in Workspace. Open **Choose cost column** and select **Metered spend** above the 720 and 80 entries. Check the invoice number before choosing a receipt. R-1 belongs to AX-317. R-2 belongs to this invoice, AX-694. The same arithmetic and dispute checks as April apply. Open analysis and follow the largest charge back to its source.

* For [a shorter bill](../../yawn/examples/mapping/storage.csv), try **Choose a range of rows**. Selecting just the first row leaves out USD 80. Correct the selection without re-uploading.
* Compare [usage debits](../../yawn/examples/mapping/compute.csv) with [a contradictory extension](../../yawn/examples/mapping/error.csv). A heading can suggest a cost. It cannot establish that quantity times price agrees.
* Inspect [two competing figures](../../yawn/examples/mapping/opaque.csv). Ask the issuer which column is billed and what the other represents. A matching sum cannot answer that question.

[Source inspection](../../yawn/evidence/map_inspect.py) can display bounded rectangular excerpts independently of the financial grammar. It limits that fallback to 1,800 populated cells and 90,000 characters. No inspected number becomes a posting. [Region selection](../../yawn/evidence/map_regions.py) can offer a complete schedule with recognized service labels and one defensible extended cost column. [Text schedules](../../yawn/evidence/map_native.py) use source positions. Skipping a row, changing a formula or hiding another table cannot resolve a check. Separate tables, unlabelled lists and side-by-side schedules may remain inspection-only or unsupported. This is a projection of evidence, not a rendered workbook or a general spreadsheet editor.

## Teach the reader what the bill means

Start with [July](../../yawn/examples/mapping/july.xlsx) in Workspace. Choose **Review the bill**. Open **All source entries** if you need the surrounding rows.

1. Confirm **Sparrow Finch** as the supplier name only if you recognize the title. It supplies context. It cannot establish legal ownership.
2. Choose **Work value** for the full service amounts. Both sides of the repeated heading count. Try **I’m not sure** to hold the bill, then change that answer. Earlier answers can be revisited under **Your answers**. Later decisions must be checked again.
3. Both receipts say USD 200. R-1 belongs to SF-128 and stops the review. Use **Choose another receipt** and select R-2 for SF-207. New charges are USD 819 after the credit and tax. The opening balance brings the amount before payment to USD 860. Subtracting R-2 once leaves USD 660. The dispute is still open.
4. Choose **Open analysis**. Model inference accounts for USD 720 of USD 800 in service charges. Check actual usage and contracted rates separately. The app cannot approve payment.

Compare [a priced schedule](../../yawn/examples/mapping/bridge.csv) with [another period](../../yawn/examples/mapping/cycle.csv) and [a changed rate](../../yawn/examples/mapping/changed.csv). The remembered column can still be familiar when the figures are wrong. Four units at USD 15 cannot support a USD 40 posting. [A credit](../../yawn/examples/mapping/cloud.csv) requires knowledge of the issuer’s sign convention. [A pending offset](../../yawn/examples/mapping/pending.csv) requires clarification from the issuer. No selection can erase it.

### How teaching works

The original reader runs first. For a stalled local review, [capture](../../yawn/evidence/teach_source.py) preserves source coordinates, including both sides of an explicitly separated summary. [Column proposals](../../yawn/evidence/teach_columns.py) use complete headings. The [statement](../../yawn/evidence/teach.py) tracks the disposition of every captured cell. It can recognize a supplier caption, repeated headings, section totals, dated service rows, explicit list prices alongside actual rates, four-row transposed schedules, clearly excluded prior periods with zero outstanding and a receipt register. The bounded teaching path targets small delimited, plain text and values-only workbook statements. It requires a single invoice scope, currency, total and balance.

The customer can confirm a supported interpretation or leave it unresolved. Payments shown as a signed deduction need a specific receipt reference, explicit receipt wording and confirmation of their application. The user must check their remittance. Matching amounts cannot prove a link. A sign normalization or lot suffix separation occurs on a working copy. The source remains available locally. Arithmetic checks do not validate delivery, ownership, contract terms or the customer's interpretation. No outcome authorizes payment.

[Mapping](../../yawn/evidence/mapping.py) reconstructs the ordered decisions from the attachment on each move, then calls the existing [financial checks](../../yawn/evidence/map_check.py). Local review can show the printed equation when a rate fails. The optional suggestion stores a structural digest and a column position in memory, with no saved answers. It captures role ordering, pricing structure, currency and certain section and receipt changes. Different wording or accounts may share a suggestion. Every upload requires fresh interpretation and verification. No documents are used to train a model.

Unsupported headings, competing monetary columns, missing references, arbitrary notes and multiple unresolved invoice scopes can still leave a bill inspection-only or unreadable. The rules recognize bounded language patterns. A plausible name can still hide a qualification. Check the source and leave uncertain bills on hold.

## Start with one section

Open [Harbor Branch](../../yawn/examples/mapping/harbor-progressive.csv) in Workspace and choose **Review the bill**. Confirm the Harbor service section and the **Line amount** heading. The Upland section still needs its own answer. Its USD 35 joins Harbor’s USD 65 only after the whole bill has been read and checked against the printed USD 100.

Open **Your answers** and change Harbor to **I’m not sure**. The Upland answers stay in view. Reopen Harbor to confirm that section and check its cost column again. Choosing uncertainty lets you keep working through other independent sections. **All source entries** gives you the printed values, coordinates and current roles.

Try [the same sections with receipts](../../yawn/examples/mapping/harbor-receipts.csv). Both receipts are USD 30. R-10 names FJ-81. R-11 names FJ-80 and reduces the printed balance of that invoice to USD 70. Open analysis after the arithmetic check. A printed payment without enough evidence of allocation may still need a remittance. Review the issuer’s records before any payment decision.

[Progressive review](../../yawn/evidence/progressive.py) offers reusable questions for bounded service tables, cost headings and certain printed controls. Each choice attaches to the original file and a source range. When a section changes, the cost selection that depends on it reopens. Full settlement still requires coverage of every material entry, compatible invoice scope and units, and the existing balance and receipt checks. Competing amount columns and ambiguous payment relationships may still require clarification. Source excerpts and decisions stay in the local browser session.


## Resolve an entry and add remittance

Open [the fictional Harbor bill](../../yawn/examples/mapping/harbor-recovery.csv) in Workspace. Confirm both service sections and their **Line amount** headings. The next question focuses **Tax on this invoice**, with its $5 printed value and the source locations. Confirm **Tax on this invoice**. The two sections total $100. The tax brings new charges to $105.

Choose **Add remittance** and attach [the posted register](../../yawn/examples/mapping/harbor-allocation.csv). Both receipts say $30. R-10 names FJ-81. R-11 names FJ-80, the invoice under review. Confirm the source match to reconcile $75 due. The remittance corroborates the printed $30 deduction and the calculation counts it once. This local arithmetic check leaves funds clearance and payment approval to your separate records and controls.

Use **Remove remittance** to put the balance back on hold and keep your invoice answers. Try [the pending register](../../yawn/examples/mapping/harbor-allocation-pending.csv) to see why a status or an amount can keep the result unresolved. You can replace the register or ask the issuer for a current allocation statement.

The recovery questions cover a bounded set of expressly labelled tax, credit, subtotal and opening-balance rows. The row must have one readable value and a supported interpretation. An ambiguous role, unsupported control layout or incomplete scope still needs clarification. A detached remittance must use one UTF-8 CSV or TSV table of up to 200 payment rows and 128 kB. Include receipt and invoice references, currency, and a column explicitly labelled as an applied or allocated amount. A gross receipt amount and an allocation status alone leave the invoice held. A clearly labelled payment applied or received may be printed as a negative deduction. The reader preserves that sign in source review and checks its magnitude against the positive applied amount on the remittance. Ambiguous numbers, duplicate or split receipt IDs, and multiple allocations for the printed payment need a clearer register. Source content and attachment decisions stay in the current local session.

## Check a signed payment across worksheets

Open [the Harbor workbook](../../yawn/examples/mapping/harbor-sheets.xlsx). Confirm the service table and **Line amount**, then compare the invoice number and currency printed on each worksheet. Choose **Review these sheets together**. The matching USD 100 invoice totals corroborate one another while the service lines enter the calculation once.

The Summary tab prints payment (30.00) and names receipt R-11. Use **Add remittance** with [the posted register](../../yawn/examples/mapping/harbor-allocation.csv). Check the invoice, currency, receipt, and applied amount, then choose **Confirm match**. The result is USD 70 due. Select **Payments subtracted** to see the original signed value and the independently read allocation. **Remove remittance** withdraws the checked balance and retains the three worksheet answers.

Try [the conflicting workbook](../../yawn/examples/mapping/harbor-sheets-conflict.xlsx). The two references disagree even though the printed totals match. Review stops before a link is offered. In worksheet review, each material tab needs its own printed invoice number and currency. An in-workbook remittance needs one explicit applied amount and an exact receipt reference. Incompatible scope, repeated conflicting controls, unclear statuses and split allocations require a clearer export. Existing indexed statements keep their original review rules.

## What is checked

The normal reader and existing questions take priority. In the local Workspace, the optional review covers a single small unresolved attachment with recognizable service amounts and a printed control. Supported patterns include CSV and TSV records, values-only XLSX, bounded text, simple email and static HTML statements, and some structured JSON and JSONL. The viewer shows excerpts and coordinates, not a facsimile. Text positions count Unicode code points after the optional BOM. Delimited records report both logical row and starting line. JSON locations use ordinal fields and items. Worksheet locations use tab order and original cell addresses.

* [Workspace intake](../../yawn/web/inbox/intake.js) keeps a reversible path in the current tab. [The viewer](../../yawn/web/inbox/mapping.js) sends only choices alongside the original file. No client-entered prices or totals are accepted.
* [Grid](../../yawn/evidence/map_grid.py) and [text](../../yawn/evidence/map_text.py) readers extract source roles. [Selection replay](../../yawn/evidence/mapping.py) binds the ordered decisions to the file bytes, parser version, roles and coordinates. The digest detects stale choices. It is not an authorization token. The server reconstructs every step, including acceptance.
* [Financial verification](../../yawn/evidence/map_check.py) feeds all evidence through the shared ledger and integer settlement checks. Subtotals, invoice totals, tax, credits, account history and printed due have distinct roles. A selected subset cannot hide an omitted line. An allocated receipt corroborates or supplies a deduction once. An unrelated receipt requires a distinct explicit reference. Earlier disputes stay visible.
* A checked charge can exist without a checked balance. A verified calculation establishes arithmetic on the supplied records only. Confirm authenticity, contract prices, real payment status and disputed obligations separately. No payment, enforcement or saving follows from a check.

## Boundaries

Use this locally with documents you are allowed to view. Opening review explicitly returns source excerpts to this browser over loopback. Private text can be visible on screen. Do not share the screen with unauthorized parties. After a checked table you may choose **Suggest this column next time**. Only the structural signature and column index stay in this tab’s memory. Use **Forget this suggestion** to remove it. A similar layout can highlight the wrong column. Confirm against the new source every time. No account access or remote parsing. Reload clears the session. Source coordinates and disclosed decisions do not prove real ownership.

Guided review is capped at 512,000 input bytes, 600 extracted entries and 180,000 excerpt characters. Larger files keep the existing import route. For unsupported files, request a single final values-only statement, with service descriptions, extended amounts, currency, itemized adjustments, invoice total and applied receipts naming the invoice. Complex layouts, multiple allocations, unclear signs, units or rates, unsupported formulas, images and scans may require a new export. The mapper cannot assign arbitrary meanings to unknown fields. Use an itemized usage export with model, provider, workflow, dates and rates for deeper attribution.

## Reproduce

```sh
python3 -m unittest discover -s tests/unit -p 'test_map*.py'
python3 -m unittest discover -s tests/unit -p 'test_table_review.py'
python3 -m unittest discover -s tests/unit -p 'test_teach*.py'
# With the Chromium and PDF tools pinned in .github/workflows/offline.yml
bash scripts/verify.sh
```

The full verification runs against a Git archive of the current commit. Browser coverage includes touch, keyboard, four widths, correction, reversibility, session reset, a separate tab and interruption. The examples and assertions are synthetic and do not predict accuracy on customer documents.

### When dispute wording is unclear

An explicit active notice stays visible when reviewing the calculation. If the reader recognizes dispute language but cannot tell its status, it asks you to check the wording with the issuer. A denial or closed notice does not clear other disputes. Unresolved financial notes can still block analysis. A quiet preview cannot certify the absence of disputes.
