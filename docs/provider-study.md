# Provider export study

## Preregistered rules

Start at PR 63. An independent AI evaluator working from the published input and comparison documentation authors fictional billing files and hand-set answers. The evaluator cannot inspect implementations or previous panels. Freeze the case descriptions, bytes, expected amounts, printed controls, movements and hold stages in two SHA-256 seals before running either split. Review only discovery outcomes until fixes are committed. Preserve the first holdout report before inspecting the holdout. Subsequent runs are regressions. Never pool this study with earlier rehearsals or infer customer success from it.

Use the isolated worker parser and financial review for every case. Require exact accepted currency, totals, control state and paired movement, and provider leader where specified. Reconstruct provider sums and brief citations. Require invalid files to stop at the designated file or comparison stage. Unexpected exceptions, timeouts, wrong figures and unsupported acceptances are failures. Preserve disputed answers and record any interpretation separately.

Measure browser advice separately using the actual local script and no answer key or saved history. Record warnings, checks and deferrals. Distinguish actionable export-specific guidance from a generic heading rejection. A workbook deferred to the bounded reader is not a browser validation. A raw provider report containing invoices, units, tax, balances or multiple accounts must not silently become a bill by dropping columns or guessing units.

Also replay through disposable PostgreSQL workspaces. Exercise signed owner previews, attempt saves without scope and with contradictory scope, then save only authorized, supported cases. Confirm rejected replacements preserve the prior review. Where the files cannot reveal whether account sets match, measure arithmetic separately from authorization to save. Supplying equivalent totals cannot prove common scope. Count these cases in the panel, report them separately and never submit an affirmative attestation for unknown scope.

No live providers, external data, real participant observations or vendor-specific compatibility claims. Keep original safeguards, fixtures and regression gates intact.

## Results and reproduction

Run both commands from the repository root with the enterprise test dependencies and Playwright Chromium installed. Use disposable PostgreSQL as in `enterprise/verify.sh` for the workspace tests.

```sh
python -m evaluation.score_blind discovery --study provider_study
python -m evaluation.score_blind holdout --study provider_study
python -m enterprise test enterprise.test_provider_study enterprise.test_scope_confirmation
```

| Sealed split | First run | CSV / XLSX | Pairs | Arithmetic accepted | Held | Matched |
| --- | --- | --- | --- | --- | --- | --- |
| Discovery | 48145a3 | 33 / 9 | 8 | 11 | 23 | 34/34 |
| Holdout | 6977787 | 17 / 26 | 9 | 10 | 24 | 34/34 |

The two initial runs used different revisions. The final replay retained all 68 outcomes. Each split included one arithmetically compatible pair with unverified coverage. Both stopped before the second save when confirmation was withheld. A separate regression reproduced a contradictory form submission on an ordinary supported bill before the discovery run. Both applications now require exactly one affirmative answer. The system cannot detect a concealed change of payer from identical four-column exports. The person saving must check the source.

Eight discovery portal layouts initially received generic column advice. Preflight now gives four coverage prompts, two settlement prompts, one units prompt and one usage prompt. After opening the holdout we refined three CSV warnings and six supplier workbook holds. The browser deferred all 35 workbooks to isolated preview. The local browser check evaluates each file independently, so comparison failures belong to the server. Guidance is heuristic, draws on bounded heading text, never authorizes a save and cannot establish export provenance. We measured the rule selected, not whether a person successfully corrected the file.

Examples worth replaying include a parent rollup alongside child charges, a payer change behind identical EUR 42.20 figures, an earlier bill uploaded second, and a USD 0.000000000001 residual after offsetting large movements. The panel exercises synthetic layouts, not live vendor integrations. The original evaluation remains a separate gate. Future blind claims require newly authored, sealed cases.
