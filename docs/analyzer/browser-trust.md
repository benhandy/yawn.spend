# On-device processing and trust boundaries

This is a defensive design and test record for the browser analyzer. This design review used synthetic files. A [separate replay](browser-scale.md) also exercised selected public documentation examples. No customer data, penetration test, certification or independent professional assurance is implied.

## Data flow

```text
Public demo                  Dedicated static origin
fictional examples ──link──► HTML + font + runtime + application
                                          │
                              trusted browser tab
selected files ─────────► size and type checks
                                  ↓
                     private in-memory blob worker
                     bounded readers → Python engine
                                  ↓
                    reviewed dates, rows and exact amounts
                                  ↓
                evidence, budget check, separate simulation
                       │                      │
             deliberate local exports      Clear or leave
             brief / print / .yawn          drop app references
```

The diagram shows the proposed handoff in the local preview. The live demo currently leads to fictional records only. No network path carries selected billing bytes or results in the analyzer design. The host serves application bytes and can see connection metadata such as IP address and path. Browsers may issue infrastructure reports. Never put sensitive values in a URL. No server session, persistent application storage, cloud backup, mail or analyst support session exists.

## Invoice file references

Read the three parts together. In `Review K7M4-Q9TX · Invoice file B2CH · Check 2`, the review code identifies one open set of billing sources. The file code identifies the exact accepted invoice bytes in that review. The check number orders successful invoice checks, including repeats. A higher number does not establish a newer issue date. Compare reports only from the same known review. These labels cannot authenticate a file, prove payment, identify a supplier's revision or explain a change.

Renaming a file keeps its code. Whitespace, encoding, field order or allocation changes can change it. Rechecking the first file after the second restores its original code with a higher check number. Budget changes keep the accepted reference. A rejected replacement leaves the reference and count intact. Accepting different sources, reopening even the same sources, Clear and page exit discard the index. A saved .yawn contains the billing sources alone. Those sources can themselves contain identifiers.

The browser generates a nonextractable HMAC-SHA-256 key for this review. Web Crypto signs the selected bytes for private equality lookup. Only after worker acceptance does the app assign random labels with `crypto.getRandomValues`. It keeps the key, private tags, codes and counter in memory alongside the current evidence. Old invoice bytes are unnecessary for the index. Neither key nor tag goes into worker messages, reports, browser storage or saved files. Dropping references is not guaranteed memory erasure. Recipients can correlate exports from the same review. Downloaded copies remain under their control.

An unkeyed public fingerprint would allow comparison across sessions. A fresh random receipt per upload would lose equality on repeat. Normalizing parsed fields would merge distinct files. The private index avoids all three problems without persistent secrets.

The alphabet has 32 symbols. Review codes have 40 random bits, so two independent reviews can coincide with probability 1 in 2^40 under uniform draws. File codes have 20 bits and are unique within a review by collision checking. They are intentionally unsuitable as global identifiers. The app allows eight draws to find a free file code and caps the index at 1,024 distinct accepted files per review. Missing cryptography, exhausted retries or capacity hold a new file and preserve the previous result. No weak fallback or automatic eviction. Export the current brief before starting a separate review.

## Comparing accepted invoices

A comparison belongs to the latest billing period in one active review. Each attachment must first pass the existing provider-specific worker checks against the same source files. For AWS the export must also bind the invoicing entity. Without that optional field, individual findings still work but no comparison is shown. Azure uses its fixed issuer and requires the matching account, profile, invoice ID and month. A changed provider invoice ID cannot be inferred to be a correction. Obtain the matching export and start a separate review.

The first accepted file has no baseline. A different accepted file advances the baseline to the last accepted check. A repeat advances only its own check number. For A → B → B the final comparison uses A at Check 1 and B at Check 3. A subsequent C compares against B at Check 3. A return to A compares against the immediately preceding distinct file. Formatting alone can produce a distinct file. A budget edit, a rejected upload or a canceled operation cannot supply a new baseline.

The signed pretax difference is invoice before tax minus recorded charges. The change column is current minus previous. The headline measures the change in absolute distance from zero, with crossings reported explicitly. Moving from USD 2,400 above to USD 2,400 below changes the signed difference by −4,800 while leaving its magnitude at 2,400. A resolved gap establishes arithmetic agreement only. Reported invoice changes cannot prove savings, causation, payment or approval.

The browser compares validated decimal strings in integer trillionths. One derived snapshot contains the previous check and file code, four rows of previous, current and signed change amounts, gap direction, status and magnitude change. No earlier invoice bytes, issuer names, IDs or chain of snapshots are needed. The existing private equality index is unchanged. The comparison is excluded from .yawn saves and discarded on accepted source replacement, reopen, page exit or Clear. Exported summaries, evidence and printouts remain under the recipient’s control.

## Lifecycle and residual risk

| Step | What the app handles | Boundary |
| --- | --- | --- |
| Open | Static executable HTML and runtime assets | Trust the exact file or origin. No shared workspace cookies, service worker, analytics, CDN libraries or API clients |
| Choose or drop | User-selected bytes in memory, suffix used for format, sizes for limits | Clear the file input immediately. Filesystem name and metadata stay out of the worker request. An editor or extension may retain files |
| Parse | Up to two 1 MB exports with 500 standard or 4,096 native rows each, or a [single plain native CSV](browser-scale.md) up to 4 MB and 12,000 rows. Selected 200 KB invoice, 2.75 MB saved container | The distribution worker uses [separate readers](browser-runtime.md) for one bounded gzip member or a single values-only worksheet with at most 8 MB of expanded parts. Every restored source passes the same checks. JSON keys unique. Values only. 30 s job deadline, no hard browser memory quota |
| Hold or replace | Fixed advice plus relevant row and amount information | Callbacks detached. The previous accepted review remains usable. Dismissed errors and canceled comparisons are cleared. Protect the screen from observers |
| Compare | File order restored by dates. Check known source identity, currency, length, coverage and scope before confirmation | Missing entries remain unknown. The user must still verify aliases and accounts. No inferred payment or savings |
| Inspect | Verified amounts and references rendered via text nodes | Filtered table names show selected subtotals separately from full bills. ISO source dates preserve context when copied. No formulas or untrusted HTML |
| Forecast | User-entered limit, dates, declared full scope and device UTC clock | Snapshot only. A changed UTC date suppresses old projections on focus, visibility, periodic checks and brief generation. A bad device clock or later correction requires a fresh check |
| Export | The summary TXT contains financial findings and references. The full TXT and print view include charge rows and any invoice and forecast details. A .yawn contains raw billing sources including unused fields, without encryption | Explicit downloads use generic names and revocable blob URLs. Printing, sharing, device sync, extensions and stored copies remain outside the app. No automatic clipboard writes |
| Reopen | Saved JSON is decoded in the worker. Recompute from the file bytes, reconfirm scope, ignore cached conclusions, never reload separate invoices or budgets | A modified but internally consistent source can still look plausible. No proof of authenticity |
| Cancel, crash or time out | Confirmation of Clear invalidates work synchronously. Idle workers retire after 60 seconds, subject to timer throttling. A generation counter rejects late messages. A busy worker that has received evidence is stopped | A canceled startup worker has only runtime code. Detach all job callbacks and retire it at readiness or after 30 s. An immediate retry can reuse that code-only boot. Interrupted initialization does not accept a partial review |
| Clear, reload, leave | Drop bill and plan state, reset forms, tables and labels, revoke pending links and retire workers on Clear or pagehide | No undo or server recovery. Other tabs, originals and downloads remain. A crash may bypass cleanup. Garbage collection, swap, browser history and secure erasure are beyond application control |

## Threats and controls

- **Untrusted file or saved container.** Narrow input contracts, bounded expansion and plain-text rendering follow the principles in the [OWASP file handling guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html). The analyzer has no server upload path. Documents with unsupported ledger roles, inconsistent controls, ambiguous dates or duplicated keys must be held. The tool cannot establish completeness or detect consistent upstream mislabeling.
- **Origin and embedding.** A separate static origin has no need for account privileges. CSP denies default loads, form actions, base changes and connections, pins inline script and style by hash, limits workers to blob URLs and permits WebAssembly compilation. No JavaScript unsafe-eval permission. Blob workers inherit the document policy as described by [MDN](https://developer.mozilla.org/en-US/docs/Web/API/Web_Workers_API/Using_web_workers#content_security_policy). The hosted profile adds an HTTP [frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors) restriction, frame denial, no-referrer, no-store, opener and resource isolation and permission restrictions. A local file lacks HTTP-only protections. Never embed the analyzer into the marketing or authenticated app.
- **Compromised distribution.** The [WebAssembly sandbox](https://webassembly.org/docs/security/) does not authenticate the code that created it. The host can replace both HTML and CSP. Restrict publisher access, keep an independently trusted source revision, inspect pinned dependency changes, compare clean builds and follow the [operator guide](../browser-release.md). npm audit covers known registry advisories, not the entire compiled runtime. Review Pyodide, CPython and Emscripten releases and license notices separately. The inventory covers shipped inputs and direct build dependencies, not a full upstream component attestation.
- **Shared machine or old copy.** Follow [OWASP storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html#storage-apis). Use de-identified data in a clean profile on a trusted device with no unnecessary extensions. Clear and close after use. Download only if authorized to retain the resulting data. Verify a new copy when the operator announces a correction.
- **Incorrect conclusions.** The authoritative Python engine keeps money as exact units. The UI groups verified strings. Scope and chronology precede analysis. Forecast and invoice evidence never rewrite billed rows. A match is arithmetic evidence only. A single daily export cannot establish the reason for a change. Preserve the original source of record.

## Findings and verification

| Priority | Finding and impact | Correction and evidence |
| --- | --- | --- |
| High | Firefox could lose the tab on immediate Cancel during WebAssembly startup | Separated startup retirement from jobs. Three click repetitions, keyboard cancellation, retry and full local HTTPS checks passed. Keep Firefox as a CI gate |
| High release gate | Local-file controls alone could not demonstrate hosted isolation or withdrawal | Separate static inventory and header rules, two-origin HTTPS tests, removal and restore drill. Verify real host after approval |
| Medium | Visible and accessible labels above a filtered table could be mistaken for that provider's total | Provider subtotal, shown counts and distinct full-export controls. Original dates and copyable row references. UI and frozen panel checks |
| Medium | A financial brief could expose invoice and budget details without explicit notice | List every export category before download or print. Unencrypted copies remain sensitive |
| Medium | A saved container could have duplicate keys. Workbook budgets inherited larger CLI limits | Strict worker decode and prior expansion limit. Regression fixtures in test_engine |
| Medium | A tab could keep yesterday's estimate open or show a late response after interruption | Recheck UTC date before generating advice and exports. Invalidate superseded jobs. Resume, cancellation and recovery checks |
| Low | Original hero uses “Upload” while the tool processes locally | Hero stays protected. Explain the distinction at selection, on supporting pages and in the local demonstration transition |

The earlier results below describe the local research edition. See the [distribution retest](browser-validation.md). See [runtime disposition](browser-runtime.md) for the narrower release policy. The independent AI panel froze 138 cases before the initial review. It exercised 136 worker cases and two UI journeys. One optional alias with punctuation was excluded in advance and held conservatively. All 137 scored cases passed the final replay, including 80 amount checks, 30 comparisons, 73 hold checks, 80 traceability checks and 27 decision checks. Categories overlap. The earlier 32-case panel separately retained 13 exact results and 19 holds. Real provider compatibility, user comprehension, physical phone behavior and independent professional security review require further evidence.
