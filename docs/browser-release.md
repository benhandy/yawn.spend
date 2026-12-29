# Browser analyzer · release decision and operator guide

**Local candidate only.** The [live tour](https://yawn-spend-demo.pages.dev/) remains fictional. No analyzer has been published. The first permissible release is a separate static project for de-identified, supported files, following owner approval. Only the [restricted distribution](browser-runtime.md) is eligible. The local research build includes additional readers and must stay private. Neither this document nor a source merge grants approval. Continue testing with synthetic data.

Read the [current verification results and open gates](browser-validation.md) before attempting any release.

## Choice of distribution

| Dimension | Standalone HTML | Static HTTPS | Recommended hybrid |
| --- | --- | --- | --- |
| First use and access | Download, unzip, open locally | One navigation, no install | Open directly or keep a copy |
| Desktop and mobile | Desktop file handling is simpler than mobile previews | Easier mobile entry | Initial scope is desktop only. Phone support is deferred |
| Trust | Verify once, pin a copy, no host on reopen | Trust each served revision and host | Published revision and separately verifiable offline option |
| Network and performance | Local reads after download | Full engine at every cold load | Same first load, optional second download |
| Isolation | Browser file-origin constraints | Dedicated origin, response controls | Separate from tour and accounts, no remote financial service |
| Financial integrity and accessibility | Same engine and semantic UI | Same, plus download link | One implementation, two tested outputs |
| Updates and recovery | Users must replace old copies | Withdraw or roll back centrally | Notify about obsolete copies and roll back online |
| Operating burden | Provide version and instructions | Monitor hostname, headers and availability | One static tree, one additional download to verify |
| Incremental static request fees | USD 0 | USD 0 | USD 0 under the assumptions below |

This favors a direct start for most visitors. A verified standalone file better suits someone who wants to disconnect before choosing evidence. No service worker, persistent browser cache API, account or sync. Without a connection an already loaded tab can calculate and export. Refreshing the hosted page or downloading the offline edition needs a connection.

## Build, inspect and rehearse

Use a clean checkout, Python 3.13, OpenSSL and the [pinned npm and browser setup](on-device.md). At the repository root run

```sh
npm ci --prefix browserdesk --ignore-scripts --no-audit --no-fund
npm audit --prefix browserdesk --audit-level=high
python3 -m unittest browserdesk.test_engine browserdesk.test_release
python3 -m browserdesk.build
python3 -m browserdesk.release
python3 -m browserdesk.release --check
node browserdesk/runtime-check.cjs
python3 -m browserdesk.build --distribution
cmp reports/distribution.html reports/analyzer-release/on-device.html
node browserdesk/check.cjs
node browserdesk/check.cjs chromium reports/distribution.html
node browserdesk/mobile.cjs chromium
node browserdesk/mobile.cjs webkit
python3 -m browserdesk.rehearse
python3 -m browserdesk.rehearse --browser firefox
python3 -m browserdesk.rehearse --browser webkit
python3 -m browserdesk.preview
```

Install the corresponding Playwright browsers first. The preview pairs [the original homepage](http://127.0.0.1:8790/) and [the browser tool](http://127.0.0.1:8791/) on loopback only. Stop with Ctrl+C. The demo copy changes the destination of Start an analysis and explains local processing in supporting pages. The live homepage retains “Upload a file” and opens a fictional review. The local preview leaves its protected text and composition intact. No supported path pairs the analyzer with an authenticated workspace.

The HTTPS rehearsal starts two temporary ports. It uses a local certificate, pins its public key in an isolated Chromium process and trusts the test certificate in the local Python checks. Only the isolated Firefox and WebKit test contexts ignore the local certificate error. These tests do not verify real DNS, a public certificate or CDN behavior. The harness exercises navigation, the ZIP download in Chromium, cold cancellation, a corrected synthetic import, Clear while processing, reload and recovery. It switches the local listener to the exact withdrawal archive, checks the paused page, gzip, prior download and missing routes, then restores the exact site archive and compares response bytes. No external control endpoint.

## Test on another device

After verifying the release, run `python3 -m browserdesk.device` once in a clean build directory. Run `node browserdesk/device.cjs` for the offline regression. Keep reports/device-check.html **outside** every upload. This test copy contains the offline analyzer with one additional pinned script, fictional bills and a simulated download destination. Open it directly in a browser, tap **Run check** and record the seven results or the first incomplete step. Record a document preview that cannot run scripts as an unavailable browser test.

Use the actual release for the [manual return visit](browser-validation.md#reproduce-the-change) on each target. Record device, OS, browser, exact artifact digest, cold and repeat times and last successful step. Check cancellation, background and resume, reload, the system picker, download destination and saved review reopening. Include a wrong file and verify the previous brief survives. A diagnostic pass alone cannot confirm system file handling or memory limits.

## Desktop coverage

Run `node browserdesk/desktop.cjs reports/analyzer-release/on-device.html chrome` with installed Chrome. Repeat with `msedge` on Windows. This exercises the browser picker event, real downloads and reopening. It cannot certify OS dialogs, extensions, policies or device trust. Record actual browser versions. Keep Safari outside advertised support until independently verified with native file handling. Existing small-screen tests remain regressions. Phones are outside this release.

## Candidate 1.1.0-rc.5

The following SHA-256 values identify one local build of the browser code at commit 40ad2d141ae2392c5456c44f25dece827e9c06b5. These bytes must match the approved release. The reference packager used CPython 3.13.2, host zlib 1.2.12, Node 23.7.0 and npm 10.9.2 on macOS. Other compressors or toolchains can change the bytes. Compare a second clean build using the same tools. A mismatch requires review.

| Item | SHA-256 |
| --- | --- |
| site.zip | `5d9a7b0b502c6d0a6f1d39e800d1e0a22293121437005332fb5cd81a93b30692` |
| site/index.html | `cd31e7f7cd0a280239fffa96f6dcc592dd15583472c63777a76b92ccb4ccafe4` |
| site/yawn-spend-offline.zip | `8a4fbf57c2cff189962fc60bcba0bfdd5f8c2078bcef5ffaae11a99bdd165b11` |
| on-device.html | `860e7ccebff7b633f695920dd881f2a1fc463d4079cec4c5df63a0d316bc2b10` |
| inventory.json | `6159270f8359f64909cfd1b44379c394f6835356325dc7f9f69b5ab38bd540e3` |
| withdraw.zip | `44edd165a1282cda0a8f0dff4fcd3e130bd93593fb4aa037c5ac65dc8607024d` |

For a downloaded copy, confirm the version under **What stays on my device?** Compare the archive before opening it, then the HTML before selecting any files. On macOS use `shasum -a 256 on-device.html`. On Windows use `Get-FileHash -Algorithm SHA256 on-device.html`. Use this record at an independently trusted Git revision or an operator-approved signed release record. A digest beside the download cannot establish authenticity. There is no signing service or automatic update channel in this release. An attacker controlling both the project and distribution could replace both records.

## Release procedure after separate authorization

1. The repository owner [@benhandy](https://github.com/benhandy) controls release, withdrawal and restoration. No delegates or automated deployments are authorized. Use the [reporting route](../SECURITY.md). Confirm availability, private reporting and access to the free project before release. A public issue is only for a request for private contact. Never post incident details, files or identifiers. Review dependency notices, the scope of the privacy explanation, selection, cancellation, download and reopening in each advertised desktop browser, and accessibility evidence. Verify checks against the actual merge. Approve a specific digest, origin, incident process and audience. No confidential finance rollout on the strength of an AI review.
2. Use a new, dedicated [Pages Direct Upload](https://developers.cloudflare.com/pages/get-started/direct-upload/) Free project without a Git connection. No shared authentication, custom domain, analytics, injected scripts, HTML rewriting, Functions, billing, object storage or cookies. Check the operator and plan privately. Stop for costs or an unexpected hostname. Never reuse the demo project. Keep credentials out of builds, logs, arguments and commits.
3. Rebuild and check the inventory. Upload **only** reports/analyzer-release/site from a clean Wrangler tooling directory without Functions or configuration. The only entries are index.html, 404.html, _headers and yawn-spend-offline.zip. The dashboard can accept the reviewed site.zip. Never upload the parent, withdrawal package, release report, repository or local data. Verify Cloudflare actually applied [the header rules](https://developers.cloudflare.com/pages/configuration/headers/).
4. Check production and deployment URLs separately after propagation. Require trusted TLS, exact decoded HTML and ZIP, correct MIME types, no unexpected cookies or injections, denied framing, no-store, absent private routes and a real 404. Use synthetic charges only. Verify download and reopen, local evidence, Clear, no unexpected requests, mobile interaction and disabled scripting. Host error reporting and access logs are outside the app. Stop on any discrepancy.
5. Only with separate approval for a demo update, replace the loopback destination in the reviewed handoff with the exact approved HTTPS origin and validate all cross-origin links. Rebuild the demo separately and repeat [the homepage and rollback checks](static-decision.md). Never use a configurable query-string destination. Preserve the original first screen, never publish preview files and never expose a loopback URL.
6. Record source and deployment IDs, operator, UTC time, retained immutable copies and digests privately. Log out of temporary tooling. Rehearse each subsequent release on loopback. Repeat the frozen tests and check dependencies before replacing the recorded digests. Monitor provider changes and review updates at least monthly.

## Incident and recovery

The owner makes the stop decision. There is no staffed response SLA. If the owner cannot respond and no substitute is explicitly authorized, defer launch. Maintain a private release record with the approved artifact hashes, commit, UTC time, operator, project and production and deployment URLs, last safe deployment ID, prior exposed IDs and last drill result. Retain verified copies of both archives outside the hosting account. Recheck after any account change. Keep tokens and customer evidence out of the record.

1. **Stop.** Treat a plausible financial misstatement, unexpected transfer, tampered response or affected runtime as urgent. Freeze promotion. Do not ask for a real bill. Identify the affected versions with synthetic examples and the record above.
2. **Contain.** Follow the rollback or withdrawal procedure below. Verify root, query variants, missing routes, download and old deployment URLs in a clean browser. If any unsafe version remains available, keep the incident open. The withdrawal page must return no analyzer code and the former ZIP route must return 404.
3. **Recover.** Correct, re-review, rebuild from a clean commit, verify against the approved manifest and replay both operator archives over local HTTPS. Require new owner approval before restoring. Confirm delivery with synthetic data, review all still-accessible URLs, record actual outage and remediation times, publish an approved version notice and repeat the affected financial checks. A local drill provides no CDN recovery-time guarantee.

For a wrong result, compromised asset, origin or privacy concern, stop promotion, isolate the issue and remove any live handoff. Preserve redacted version and incident metadata only. With a known good deployment, use [Pages rollback](https://developers.cloudflare.com/pages/configuration/rollbacks/) to the retained verified production ID. If none is safe, verify and unpack withdraw.zip separately. Its only entries are inert index.html, 404.html and _headers. Publish only this replacement under incident authorization, or disable the dedicated project. Check the root, both download and deployment-specific URLs, caches and all still accessible older versions. A new deployment does not revoke older deployment URLs. Remove unsafe accessible deployments under the incident procedure. Verify the demo still works.

Record the affected versions and warn users through an approved channel before re-enabling the analyzer. Downloaded copies and open tabs cannot be remotely recalled. Stop using affected files. Replace from a verified release, close old tabs and recheck original evidence. Restore only after independent correction review and a repeat of the release checks.

## Monthly cost model

As reviewed on 29 December 2026, [Pages static asset requests](https://developers.cloudflare.com/pages/functions/pricing/) are free and unlimited without Functions. The [Free project limits](https://developers.cloudflare.com/pages/platform/limits/) include 500 builds per month, 20,000 files and 25 MiB per asset. Direct Upload accepts 1,000 files by dashboard or 20,000 with Wrangler. Uploads, builds and retained deployments are separate limits. Verify account-specific limits, prior version retention and [free-service and acceptable use terms](https://www.cloudflare.com/terms/) again before publishing. Free service can be withdrawn. No commitment to sustained bandwidth, uptime or a perpetual price is inferred.

Assume one visit each, 10.641 MB of fictional demo assets per visit (all variants as a conservative illustration), one 6.577 MB compressed analyzer response and a separate 6.577 MB ZIP downloaded by 10% of visitors. Decimal GB. Actual cache, compression, visit frequency, reloads and media choices vary. The uncompressed analyzer page is 8.760 MB. Columns are incremental.

| Visitors | Demo GB | Analyzer GB | Offline GB | Combined GB | Static delivery USD |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 1.0641 | 0.6577 | 0.0658 | 1.7876 | 0 |
| 1,000 | 10.641 | 6.577 | 0.6577 | 17.8757 | 0 |
| 10,000 | 106.41 | 65.77 | 6.577 | 178.757 | 0 |
| 100,000 | 1,064.1 | 657.7 | 65.77 | 1,787.57 | 0 |
| 1,000,000 | 10,641 | 6,577 | 657.7 | 17,875.7 | 0 |

No cost allowance for staff, audits, user bandwidth or external support. Do not enable paid plans, Workers, Functions, storage, custom domains or metered integrations without a new decision. Verify hosting suitability with the provider before promoting high-volume downloads. A million visits is a scenario, not a load test.
