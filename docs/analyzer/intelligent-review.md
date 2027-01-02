# Check an unfamiliar bill

Run the commands in this guide from `yawn/`.

Use this when you can read the total but need to know which charges and receipts explain it. Start the [local application](../../README.md) and choose one fictional file in [Workspace](http://127.0.0.1:8765/workspace).

* [A disputed statement](../../yawn/examples/review/statement.txt) shows EUR 87.50 in charges. Add EUR 12 carried forward and subtract EUR 20 paid to reach EUR 79.50 due. Open the dispute in the original. The last line disputes the invoice without giving an amount. The largest service line alone cannot identify what is disputed. Check with the issuer before acting.
* [Two separate decisions](../../yawn/examples/review/two.csv) require evidence outside the file. First establish whether the detached services belong. Then establish whether the issuer applied the GBP 600 receipt. Only for this fictional exercise, assume both are confirmed by the issuer. GBP 2,500 plus 250 tax less 100 credit and 600 paid leaves GBP 2,050 due. Change a decision or leave the payment separate. Inspect which facts remain. A dispute remains material even when the numbers add up.
* [Decimal convention](../../yawn/examples/review/numbers.csv) has two possible scales. Compare the alternatives and check a record with unambiguous punctuation before choosing. Neither the larger nor the smaller total is inherently more plausible.
* [An unlabelled heading](../../yawn/examples/review/heading.txt) needs context. Never endorse a heading merely because it appears above an invoice.

## What the checks establish

A checked balance means the supplied evidence including any answers reconciles under the supported rules. It does not authenticate the issuer, confirm bank settlement, clear a dispute or authorize payment. An example amount under a question is conditional. A mismatch deserves investigation even when one side looks plausible. A partial reading can support individual facts while withholding the balance. Warnings have limited coverage. No detected warning cannot establish that a bill is undisputed.

Service charges, prior balances and payments serve different purposes. A receipt changes what remains due. It cannot explain lower usage. For model or workflow analysis supply dated usage with the relevant dimensions and identifiers. Avoid adding a bill to its own underlying usage.

## How it works

1. [Ordinary intake](../workspace/ordinary.md) handles tabular exports, including CSV, TSV, supported JSON and XLSX. [Normalization](normalization.md) scopes source cells and checks controls. Unknown relationships require evidence. A matching amount alone cannot link two records.
2. For a single unidentified layout, `evidence/reading.py` can try a bounded UTF-8 reader up to 512,000 bytes. It recognizes selected labelled lines, simple mail text, fixed columns and static HTML. This path requires a coherent statement and uses the same ledger. It cannot override a recognized contradiction. There is no general PDF, OCR, MIME or web renderer. Request a structured export for unsupported documents.
3. `evidence/text_notices.py` can retain explicit warnings independently of successful arithmetic. `opportunities/clarify.py` orders questions and binds Workspace decisions to their context. Editing or replacing evidence requires rechecking. Bindings detect stale selections, not identity or permission. Older programmatic clients can omit bindings. Re-preview after every change.
4. The browser reopens small supported files only on request to show their original text. This can reveal private details to anyone viewing your screen. Close to remove the text. A supported line or span is marked when available. JSON can show the whole text without field highlighting. For workbooks compare the supplied coordinates in the original spreadsheet. No macros or embedded markup run in the viewer. Use synthetic or redacted data and see [local processing](../workspace/ordinary.md).
5. [Optional offline proposals](proposals.md) are separate from normal review. The application does not call a model. A proposal cannot approve a financial result.

## Evidence and contributions

On a private synthetic first blind study, baseline and the initial candidate both reconciled 96 of 675 clear unfamiliar documents automatically and 64 of 120 in the one-answer group. Both missed explicit warnings. These results describe an early comparison, not customer accuracy. Use supervised review, particularly for unfamiliar formats.

Run `python3 -m unittest discover -s tests/unit -p 'test_text*.py'` and the same command with `test_clarify.py` for focused checks. Run `bash scripts/verify.sh` with the [offline workflow dependencies](../../.github/workflows/offline.yml) for the committed source including browser journeys. To add a format, contribute a small fictional example, an independent arithmetic check and an almost identical case that must stay unresolved. Test reordered rows, invalidated answers and how the original evidence is located. Keep private files out of Git.
