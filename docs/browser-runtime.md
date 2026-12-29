# Browser runtime disposition · 29 December 2026

## Release boundary

Only the restricted 1.1.0-rc.2 profile is a candidate for Pages and its optional offline download. It accepts supported uncompressed CSV, TSV and JSON, with existing evidence requirements. Reopen checks the original bytes of each saved file against that policy. Request the provider’s original text export. Never rename archives, discard adjustments, or flatten an unsupported statement to force a result.

The research build keeps the full parser and financial regression suite. Use trusted synthetic inputs there. Do not distribute it, its XLSX examples or any older release as an alternative to the restricted profile. This restriction concerns browser distribution only. It changes no CLI or private workspace financial logic.

## What was checked

The [npm 314.0.8 package](https://registry.npmjs.org/pyodide/314.0.8) was the latest stable Pyodide verified in this review. An independent AI reviewer matched the package to the lockfile integrity value, the five pinned assets and [upstream source revision](https://github.com/pyodide/pyodide/tree/f37a18559ae11c5f371beb1c9462a13a663fc461). The worker links a classic loader locally. The build checks the untransformed inputs. The compiled version probe runs against those installed runtime assets. Reproducible packaging does not establish compiler provenance.

| Component | Linked version | Disposition |
| --- | --- | --- |
| Python | CPython 3.14.2, wasm32 | Behind [3.14 maintenance releases](https://docs.python.org/3.14/whatsnew/changelog.html). Reviewed the [tagged patches](https://github.com/pyodide/pyodide/tree/314.0.8/cpython/patches). No evidence of the relevant archive or XML library updates there. |
| XML | Expat 2.7.3 | [Later versions](https://github.com/libexpat/libexpat/blob/R_2_11_0/expat/Changes) include attribute processing and 32-bit fixes. Size and row limits alone are insufficient grounds to clear this path. Hold XLSX. |
| Compression | zlib 1.3.1 | [Later changes](https://github.com/madler/zlib/releases) include security maintenance. Direct impact on the bounded reader was not established. Conservatively hold gzip billing input. |
| Toolchain | Emscripten 5.0.3 | See [build settings](https://github.com/pyodide/pyodide/blob/314.0.8/Makefile.envs) and [zlib port](https://github.com/emscripten-core/emscripten/blob/5.0.3/tools/ports/zlib.py). The npm registry audit does not inspect compiled libraries. |

The distributed worker validates the extension and common archive signatures before decompression. It never selects an archive reader from the contents of a text file. Tests cover original imports, saved sources, replacement retention, renamed files and invoice attachments. A UI filter alone would be insufficient. The compiled libraries remain in the runtime. Pinned application code still uses compression. No conclusion about exploitation, comprehensive patch coverage or full native dependency provenance follows from these checks.

## Reopen the gate

Before each candidate and monthly while distributed, the release owner reviews [Pyodide changes](https://pyodide.org/en/stable/project/changelog.html), [published advisories](https://github.com/pyodide/pyodide/security/advisories), upstream maintenance records and bundled notices. Record linked versions, material applicability, owner and review date. Do not rely on the browser brand, release timestamp, a clean npm audit or a prerelease tag. For a relevant uncertainty in the text path, withdraw distribution.

Require a supported patched runtime or independently reviewed reproducible backports before enabling XLSX or gzip. Refresh the lockfile, verified asset hashes, linked versions, license notices and inventory. Re-run both profiles, original financial panels, cross-engine, cancellation, memory and withdrawal checks. Require separate approval of changed formats and exact bytes.

## Device coverage

The idle worker is discarded after 60 seconds without a new job, subject to browser timer throttling. The review stays visible and a new calculation starts a fresh worker. Immutable compressed application assets remain available for that restart. Busy or retired jobs cannot deliver financial results after Clear. This does not bound browser peak memory or guarantee erasure.

Use synthetic exports to check the exact published profile on the intended devices. Include a held replacement, Clear during boot, a saved pair, a third period, backgrounding and reopening, and the largest allowed pair. Check memory pressure, file selection, download handling and accessible zoom. A desktop Safari self-test and touch emulation cannot certify iOS. The [Pyodide change log](https://pyodide.org/en/stable/project/changelog.html) also notes dropped support for iOS 18.0 through 18.5.
