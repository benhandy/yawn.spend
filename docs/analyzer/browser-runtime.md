# Browser runtime disposition · 29 December 2026

## Release boundary

The local 1.1.0-rc.6 distribution keeps ALLOW_ARCHIVES false. The operator has **not** approved publishing. The embedded runtime still contains the versions below. The deployment build replaces the two held billing paths. It does not patch, re-enable or claim to clear the original readers. Only trusted synthetic evidence belongs in the separate native research build.

## Workbook maintenance

The [saxes](https://github.com/lddubeau/saxes) and [xmlchars](https://github.com/lddubeau/xmlchars) repositories are archived. The repository owner is responsible for reviewing advisories and dependency changes before promotion and monthly during distribution. Require explicit acceptance of that maintenance responsibility before external use. A clean registry audit cannot establish ongoing support. If a relevant issue cannot be ruled out, stop distribution and follow the [withdrawal procedure](../browser-release.md#incident-and-recovery). Require independent review, worker limits and the full frozen financial replay for a replacement. Disabling a reader requires updating the picker, help, policy, tests and inventory together. Keep the restricted native paths disabled.

## Reading an export

The distribution sets PORTABLE at build time. A file, saved review or UI option cannot turn it off. Both editions use the same scope checks, table rules, decimal amounts, comparison, invoice and forecast logic. The only preconfirmed comparison consists of the two embedded fictional files. A saved file carries no prior results or consent into a new review.

- **Compression.** The worker uses the pinned [pako](https://github.com/nodeca/pako) JavaScript implementation. Finish one stream into a fixed output buffer with one byte of overflow detection. Require stream end and full input consumption. A .csv.gz, .tsv.gz or .json.gz must be one complete gzip member within 1 MB on both sides. Invoice attachments require original JSON.
- **Workbook.** Read directory metadata only with ZipFile. Check the contiguous local records, names, flags, CRC and sizes against a single directory. No extraction. Reject multi-disk, encrypted, commented archives, unsupported methods and extra data after the end record. Ancillary entry metadata carries no financial meaning. At most 256 members and 8 MB expanded. Each stored or raw DEFLATE member must have the stated length and CRC.
- **XML.** After shared UTF-8, declaration and token checks, [saxes](https://github.com/lddubeau/saxes) and xmlchars produce namespace-aware [XML 1.0](https://www.w3.org/TR/xml/) events. Bound depth, attribute count, expanded names and a per-part event budget before passing plain data to Python. Element objects hold events without parsing supplied XML through Expat. The existing table checks still reject formulas, external relationships, hidden content and ambiguous sheets. No alternative reader on failure.
- **Limits.** This is a constrained subset. Ordinary vendor files can exceed it. Do not rename, split, remove credits or retype totals to force acceptance. Keep exact originals and use a separately reviewed workflow for unsupported reports. Memory for parsed objects can exceed the byte limits. The worker deadline and idle retirement do not guarantee a browser memory ceiling.

## What was checked

The [npm 314.0.8 package](https://registry.npmjs.org/pyodide/314.0.8) was the latest stable Pyodide verified in this review. An independent AI reviewer matched the package to the lockfile integrity value, the five pinned assets and [upstream source revision](https://github.com/pyodide/pyodide/tree/f37a18559ae11c5f371beb1c9462a13a663fc461). The worker links a classic loader locally. The build checks the untransformed inputs. The compiled version probe runs against those installed runtime assets. Reproducible packaging does not establish compiler provenance.

| Component | Linked version | Disposition |
| --- | --- | --- |
| Python | CPython 3.14.2, wasm32 | Behind [3.14 maintenance releases](https://docs.python.org/3.14/whatsnew/changelog.html). Reviewed the [tagged patches](https://github.com/pyodide/pyodide/tree/314.0.8/cpython/patches). No evidence of the relevant archive or XML library updates there. |
| XML | Expat 2.7.3 | [Later versions](https://github.com/libexpat/libexpat/blob/R_2_11_0/expat/Changes) include attribute processing and 32-bit fixes. Size and row limits alone are insufficient grounds to clear this path. Keep native XML input disabled. |
| Compression | zlib 1.3.1 | [Later changes](https://github.com/madler/zlib/releases) include security maintenance. Direct impact on the bounded reader was not established. Keep native billing inflation disabled. |
| Toolchain | Emscripten 5.0.3 | See [build settings](https://github.com/pyodide/pyodide/blob/314.0.8/Makefile.envs) and [zlib port](https://github.com/emscripten-core/emscripten/blob/5.0.3/tools/ports/zlib.py). The npm registry audit does not inspect compiled libraries. |

The distributed worker validates the extension and common archive signatures before decompression. It never selects an archive reader from the contents of a text file. Tests cover original imports, saved sources, replacement retention, renamed files and invoice attachments. A UI filter alone would be insufficient. The compiled libraries remain in the runtime. Pinned application code still uses compression. No conclusion about exploitation, comprehensive patch coverage or full native dependency provenance follows from these checks.

## Reopen the gate

Before each candidate and monthly while distributed, the release owner reviews [Pyodide changes](https://pyodide.org/en/stable/project/changelog.html), [published advisories](https://github.com/pyodide/pyodide/security/advisories), upstream maintenance records and bundled notices. Record linked versions, material applicability, owner and review date. Do not rely on the browser brand, release timestamp, a clean npm audit or a prerelease tag. For a relevant uncertainty in the text path, withdraw distribution.

Require a supported patched runtime or independently reviewed reproducible backports before re-enabling either native input path. Review the JavaScript readers separately. If a reader is in doubt, withdraw and rebuild with both reader flags false and remove its picker and format claims before reconsidering distribution. Refresh the lockfile, verified asset hashes, linked versions, license notices and inventory. Re-run both profiles, original financial panels, cross-engine, cancellation, memory and withdrawal checks. Require separate approval of changed formats and exact bytes.

## Device coverage

The idle worker is discarded after 60 seconds without a new job, subject to browser timer throttling. The review stays visible and a new calculation starts a fresh worker. Immutable compressed application assets remain available for that restart. Busy or retired jobs cannot deliver financial results after Clear. This does not bound browser peak memory or guarantee erasure.

Use synthetic exports to check the exact published profile on the intended devices. Include a held replacement, Clear during boot, a saved pair, a third period, backgrounding and reopening, and the largest allowed pair. Check memory pressure, file selection, download handling and accessible zoom. A desktop Safari self-test and touch emulation cannot certify iOS. The [Pyodide change log](https://pyodide.org/en/stable/project/changelog.html) also notes dropped support for iOS 18.0 through 18.5.
