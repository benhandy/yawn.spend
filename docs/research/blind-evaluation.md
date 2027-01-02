# Blind import evaluation

Run the commands in this guide from `yawn/`.

## Rules fixed before the first run

A separate AI evaluator prepares unfamiliar fictional billing cases using the published contract without inspecting the implementation or earlier tests. The integration lead builds the runner without reading the cases. Freeze both inputs and expected outcomes before testing. Score discovery against the release after PR 61. Keep the second split unexamined until discovery corrections are committed. Report the first holdout result separately from any later regression replay. Once opened, a split cannot be reused as a blind assessment.

- Require the expected acceptance or hold. A pair expected to fail comparison must first parse independently. Parser exceptions, unavailable workers and timeouts cannot earn a correct hold.
- For accepted cases check sealed exact totals, currency and paired change. Check independent control state and leader where supplied. Reconstruct the displayed provider amounts and brief citations from source rows, including absences. Keep financial failures distinct from presentation gaps.
- Run the same source bytes through the actual browser script, without network or expected answers. Evaluate each file independently without saved history. For single-file holds count a checked result as missed advice. Track unsupported formats that defer separately. A browser warning cannot count as an authoritative hold. For accepted inputs flag incorrect warnings separately. Comparison holds are not individual-file failures.
- Keep all denominators fixed. If an answer conflicts with the published contract, preserve the original seal and report the discrepancy before any documented adjudication. Do not tune an expectation to the observed result. Zero unsupported acceptances and zero wrong financial results are required for release.

This exercise measures the covered file shapes and arithmetic only. It cannot establish success rates on customer exports, independent human assurance or absence of defects.

## Results and changes

The independent evaluator used the published input and comparison contracts and hand-specified expected amounts. The implementation team did not review the holdout examples before candidate `8b6918b95ac70fe73ccb2e76af17edd6f972fcc5` was committed. Inputs include 51 CSV and 25 XLSX files in 48 individual reviews and 14 pairs. The generated workbooks are minimal values-only packages and deliberate negative examples. They do not represent a random sample of provider exports.

| Assessment | Cases | Correct accepts | Correct holds | Missed single-file warnings | Single files deferred |
|---|---:|---:|---:|---:|---:|
| Discovery before changes | 30 | 11 | 19 | 1 | 15 |
| Discovery after changes | 30 | 11 | 19 | 0 | 6 |
| Holdout on first opening | 32 | 10 | 22 | 0 | 10 |
| Holdout regression after separator guidance | 32 | 10 | 22 | 0 | 9 |

The discovery preflight showed a payment-containing bill as ready even though the financial reader held it. It also deferred valid quoted and reordered files. The browser now takes its header aliases, reserved labels and row and provider limits from the same definitions as the reader. It checks calendar validity, decimal representation and currency controls. On first opening the holdout, a quoted regional decimal still deferred. A follow-up change asks for a decimal point without interpreting the comma.

The final single-file CSV replay gave 24 warnings and 9 check results. The other 15 single-file cases were workbooks. They get preparation guidance and go to the isolated full preview. Paired comparisons are scored by the reader and review engine. Their browser signals are recorded independently without a saved period, so they are excluded from single-file advice counts. This panel exercises the parser, review calculation and rendered brief. Database lifecycle and authenticated browser behavior remain separate release checks.

## Replay

From the checkout with [the enterprise dependencies](../workspace/enterprise-release.md) and pinned Playwright Chromium tools installed, run

```sh
python -m evaluation.score_blind discovery --out /tmp/yawn-discovery.json
python -m evaluation.score_blind holdout --out /tmp/yawn-holdout.json
```

Both commands run in the enterprise release workflow without saving report files. A new blind study needs new independently prepared data. Preserve these files and seals as regression inputs. For the next panel prioritize independently sourced, permissioned export structures, additional spreadsheet encodings and multi-account scope. Never use customer records without approval.
