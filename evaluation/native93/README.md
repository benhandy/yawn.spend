# Native cost evaluation

An independent AI evaluator prepared [panel.py](panel.py). The SHA-256 was recorded in commit 2b103d6 before the reader was written. The frozen generator creates synthetic projections, including unsupported scenarios. It uses no application code. The [runner](verify.py) checks the digest and compares exact daily values using Decimal. Scope checks recognize a returning identity, without authorizing unequal-period financial comparisons.

| Run | Exact eligible | Correct holds | Incorrect accepts |
|---|---:|---:|---:|
| First blind, reader 971110f | 87/87 | 183/189 | 6 |
| Same files after fixes | 87/87 | 189/189 | 0 |

Extra InvoiceTotal, AppliedCredit and ProjectId fields in each layout caused all six misses. A strict column allowlist resolved them. The 14 additional scope pairs passed on replay. Separate post-implementation review exposed formatting-equivalent FOCUS duplicates, mixed identity series and unrecognized prefixed pricing fields. [Regression tests](../../enterprise/test_native.py) cover these plus original line splits, correction, revocation, first issuance, return, stale forms, controls and erasure. A replay is not another blind trial.

A matched scripted April rehearsal used an AWS-shaped cost extract and an independently prepared fictional statement with an explicit Total. Compared with main 323045c, Budget and close together no longer required retyping the account or dates, or preparing either supplemental file. Across Budget, Spending and close, file selections fell from four to two. Excluding navigation, that script used 18 form interactions before and 11 after, counting fields filled, file selections, confirmations, selections and submits. The new path assumes a compatible source-rich statement. With a standard four-column statement, one supplemental document remains.

One Chromium run per version from a ready Cedar Budget screen with prebuilt files took 360 ms vs 496 ms to accept costs and 1,609 ms vs 1,956 ms to save the check. These are local automation timings including worker polling, excluding preparation, reading and thinking. They cannot demonstrate human time savings, retention, unassisted completion or first-attempt customer success. The 87 cases measure parser accuracy on eligible synthetic files only. No real provider account, invoice or participant was used.
