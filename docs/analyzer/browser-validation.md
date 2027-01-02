# Browser validation

Run the commands in this guide from `yawn/`.

## Local brief and export regression

The working copy is for local evaluation with synthetic data. The publication hold remains in effect. The versioned rc.6 digests identify the historical build only. Use a new output folder. Keep the browser-only distribution separate from the local research build.

From the checkout with the existing [test dependencies](on-device.md), run

```sh
python3 -m unittest browserdesk.test_engine browserdesk.test_release browserdesk.test_revisions public.test_build
python3 -m browserdesk.build --distribution
node browserdesk/brief.cjs reports/distribution.html chromium
node browserdesk/brief.cjs reports/distribution.html firefox
node browserdesk/brief.cjs reports/distribution.html webkit
node browserdesk/references.cjs reports/distribution.html chromium
node browserdesk/references.cjs reports/distribution.html firefox
node browserdesk/references.cjs reports/distribution.html webkit
node browserdesk/revisions.cjs reports/distribution.html chromium
node browserdesk/revisions.cjs reports/distribution.html firefox
node browserdesk/revisions.cjs reports/distribution.html webkit
```

The five journeys per browser cover reopening, rejected files, rejected checks, advancing a comparison and precision. The test drives real TXT downloads. It intercepts the application print call and exercises the print lifecycle. Separately save an actual PDF through the browser and inspect the first and last pages.

1. Open `evaluation/invoice94/example/cost.csv`. Attach the adjacent `invoice.json`. Set a USD 230,000 budget ending 30 April 2025. Expect USD 240,000 of recorded charges, a pretax invoice of USD 242,400 and a closed cycle USD 10,000 over budget. Compare the displayed summary, both TXT files and print.
2. Save the sources, clear and reopen. Both checks must be visibly unchecked without earlier figures. Repeat just one check, then both. The results must follow the evidence attached to this review.
3. Attempt `evaluation/multi95/example/azure.json` against that AWS review. Cancel a download and a print, then repeat and confirm. The earlier accepted invoice must be identified and all amounts preserved. Use the browser's own print command to check the warning even when the brief panel is closed. Correcting only a failed invoice must leave a failed bill or budget warning in place.
4. Replace the bill with a different valid source. Verify that obsolete warnings, amounts and checks disappear. Clear and check that the paper copy, dialog and screen have dropped the prior review.

The reference checks use fictional AWS tax allocations with identical controls. Compare file codes only within the same review. A repeat increments the check number and keeps the file code. A failed attempt increments neither. The test also exercises independent tabs, file reordering, redaction, source replacement and return. Chromium additionally simulates failed signing, code collisions and clearing during a delayed signature. Use a Playwright driver matching the installed browser. See [reference lifetime and limits](browser-trust.md#invoice-file-references).

The revision suite covers the [comparison lifecycle](browser-trust.md#comparing-accepted-invoices), seller ambiguity, repeats, same-name corrections, rejected replacements, budget edits, reversals, tax-only changes and Azure revisions. The generated Decimal oracle checks 5,808 distinct pairs against the browser arithmetic. Run it with Node available. To inspect print, open the fictional April AWS export and invoice above. For the second synthetic invoice, change both pretax entries to 240600.00, tax to 19248.00 and total to 259848.00 in a copy. The gap narrows by USD 1,800 to USD 600 and the invoice total falls by USD 1,944. Verify both file codes, check numbers and four signed change rows in the full report and print copy.

## Historical desktop build · 1.1.0-rc.5

**Historical results.** This build was withdrawn during a release exercise. See the [browser-only release decision](../browser-release.md) before testing. The original desktop review used synthetic files. The public tour remains fictional. Native Safari file handling is unverified. Phones are outside this release.

## Desktop review

Test one bill, a comparable pair and a return visit. Check a mismatched scope, a missing provider and a failed replacement. Follow the amount and a dated source from the summary, open the finance brief and confirm the original evidence remains available. An intermediate replay caught a regression here. The desktop test now checks that opening the brief preserves the charge rows. Compare both text downloads, then reopen the saved sources, confirm scope and advance the period. Always use fictional files for testing.

The browser checks use real downloaded bytes. They automate the browser boundary and do not confirm operating system dialogs. Run the [desktop checks](../browser-release.md#desktop-coverage) separately from the browser engine matrix and device diagnostic.

## Previous distribution · rc.4

The rc.4 offline digest in the [release record](../browser-release.md) reproduced all three financial panels below, including the two exclusions. The corrected replay is reuse of known examples. An independent AI reviewer separately froze twelve synthetic scenarios covering cent differences, reversed order, saved data, source rows and failed replacement. Both rc.3 and rc.4 passed those twelve. A separate directed check exposed an earlier file returning the old pair through **Compare next period**. The corrected path holds it and preserves the accepted brief. Intentional replacement remains available. No sample demonstrates actual customer outcomes.

Exact amounts and source references now scroll within their tables, with the explanation kept in place. The mobile regression checks actual text boundaries at normal and enlarged sizes in both orientations. GitHub private reporting was enabled and verified. This machine declined native Safari WebDriver sessions with remote automation off. The previous callback timeout remains unexplained. Use the [operator device check](../browser-release.md#test-on-another-device) and confirm the real UI separately before making native compatibility claims.

## Reproduce the change

Build the distribution with the [operator commands](../browser-release.md). Use synthetic [February](../../yawn/examples/enterprise-v1/previous.csv), [March](../../yawn/examples/enterprise-v1/current.xlsx) and [the next 28 days](../../yawn/examples/enterprise-v1/next.csv). To exercise both readers, run `gzip -nc examples/enterprise-v1/previous.csv > reports/previous.csv.gz` and select that file with the workbook. Confirm the common scope of these specific examples. Expect USD 248,000 to 312,000. Check the USD 78,000 increase at South and USD 14,000 net offset. Follow the row references, download the brief, save and clear. Reopen the saved file and reconfirm. Add the third period and verify USD 291,000 against 312,000. Clearing the session leaves downloaded files in place.

CI exercises the two packaged workers, the scope gate after leaving the example, chronological comparisons, source rows, invoice discrepancies, stale projections, malformed and mislabeled originals and saved files, replacement retention and cancellation. The larger panels below are local evaluation evidence, separate from CI.

## Original rc.3 evaluation and first-run history

Independent AI reviewers used fictional inputs and predetermined decimal expectations. The panels contain related cases. The results measure these cases only. They establish neither customer success rates nor compatibility with every vendor download.

| Panel | Result on the distribution |
| --- | --- |
| Original 32 | 13 exact accepted totals and 19 correct holds |
| Original 138 | 28 of 28 worker comparisons, up from 4 on the previous distribution. All 73 required holds. 25/25 across the five domains. One optional punctuation case still held |
| New 236 | First blind run 20.04/25. Replaying the same inputs after fixes yielded 25/25. 234 of 234 applicable cases passed, 234 of 236 overall. Two optional provider aliases held |

The fresh panel froze 299 input files, its criteria, generator and oracle under manifest SHA-256 `f3a8c939d6c3b4b73c6eeac9cd30fbf828ba18251fdb9bf1484925fcc93c4205`. A values-only sheet called Daily costs was the material first-run gap. A separate diagnostic changed only the title. The product now recognizes that exact additional title in the browser while preserving column, amount, structure and coverage rules. The final run used the original bytes. The optional names included a comma or an accented letter. No silent alias changes.

- 130 accepted base reviews with 5,343 source rows, including 16 synthetic native cases. 35 worker pairs plus two UI journeys.
- 102 invalid primary inputs, 14 incompatible invoice checks and six unsuitable forecasts correctly held. Six valid invoice checks and eight current budget cases passed.
- The UI journeys retained accepted work after a discrepancy, rechecked saved evidence and bound the third-period brief to the newest two inputs. No outside requests or page errors observed in these journeys.
- Independent source review identified a compressed invoice attachment path. The worker now checks the original JSON format before decoding. Directory entries must be empty. Neither change supplies evidence for a rejected charge.

The first integration run caught a missing default in the shared worksheet reader. The private duplicate-inspection child could no longer call the two-argument interface. Restoring the original defaults preserved the private title policy and duplicate hold. A regression checks both source types. Packaging changed, so the operator record identifies the rebuilt artifact.

## First use and device limits

Timing and memory samples below were taken before that interface repair. The browser had already supplied both arguments explicitly. Use the operator record for the final digests.

The old no-file route required downloading and reselecting a sample. A single action now runs two labeled fictional exports through the worker. After the first action, the total, driver and next check appeared at 5.17 seconds on a 1366 × 768 laptop viewport and 5.82 seconds at 390 × 844 with touch emulation. The provider breakdown was open by 5.26 and 5.88 seconds. These are single automated offline Chromium trials from navigation. No reading time, real users or provider connection was measured.

The protected hero matched all ten baseline screenshots from 320 to 2560 pixels. Chromium checked 50 layouts and 24 automated accessibility scans per edition. A 1,000-row pair retained its review through idle worker retirement and recalculated after restart. Sampled Chromium renderer memory reached about 257 MB. This is a desktop observation, not a mobile guarantee.

The instrumented macOS Safari 17.6 smoke test completed a gzip and workbook comparison, recovery, save/reopen, third period and clear on rerun. Earlier parallel runs exceeded the harness wait. The local driver adds a separate test script and matching policy hash. Playwright touch checks covered 320, 390, 430 and 768 pixels in Chromium and compatible WebKit. The default local WebKit driver had an unsupported setting, so the compatible runner was used. Physical iOS and Android, screen readers, downloads on those devices and public CDN behavior remain unverified.

A separate Chromium loopback trial started with the two original exports (.csv.gz and .xlsx), without warming up through the example. The timer included navigation, file selection by automation, scope confirmation, tracing all 168 records, downloading a brief, saving, clearing, reopening, reconfirming, comparing the third period and clearing again. Each run made only the initial page request.

| Viewport and conditions | Comparison | Brief downloaded | Finished |
| --- | ---: | ---: | ---: |
| 1366, local | 4.29 s | 4.43 s | 8.38 s |
| 390, fourfold CPU slowdown, 5 Mbps down and 150 ms latency | 16.73 s | 17.11 s | 22.25 s |
