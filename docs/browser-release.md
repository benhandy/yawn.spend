# Browser analyzer · release decision and operator guide

**Local candidate only.** The [live tour](https://yawn-spend-demo.pages.dev/) remains fictional. No analyzer has been published. The first permissible release is a separate static project for de-identified, supported files, following owner approval. Neither this document nor a source merge grants approval. Continue testing with synthetic data.

## Choice of distribution

| Dimension | Standalone HTML | Static HTTPS | Recommended hybrid |
| --- | --- | --- | --- |
| First use and access | Download, unzip, open locally | One navigation, no install | Open directly or keep a copy |
| Desktop and mobile | Desktop file handling is simpler than mobile previews | Easier mobile entry | Prefer HTTPS on mobile, offer offline on compatible devices |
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
cmp reports/on-device.html reports/analyzer-release/on-device.html
node browserdesk/check.cjs
python3 -m browserdesk.rehearse
python3 -m browserdesk.rehearse --browser firefox
python3 -m browserdesk.rehearse --browser webkit
python3 -m browserdesk.preview
```

Install the corresponding Playwright browsers first. The preview pairs [the original homepage](http://127.0.0.1:8790/) and [the browser tool](http://127.0.0.1:8791/) on loopback only. Stop with Ctrl+C. The demo copy changes the destination of Start an analysis and explains local processing in supporting pages. The live homepage retains “Upload a file” and opens a fictional review. The local preview leaves its protected text and composition intact. No supported path pairs the analyzer with an authenticated workspace.

The HTTPS rehearsal starts two temporary ports. It uses a local certificate, pins its public key in an isolated Chromium process and trusts the test certificate in the local Python checks. Only the isolated Firefox and WebKit test contexts ignore the local certificate error. These tests do not verify real DNS, a public certificate or CDN behavior. The harness exercises navigation, the ZIP download in Chromium, cold cancellation, a corrected synthetic import, Clear while processing, reload and recovery. It removes the analyzer and ZIP from the local listener, verifies the withdrawal text and 404, restores both and compares response bytes. No external control endpoint.

## Candidate 1.1.0-rc.1

The following SHA-256 values identify one local build of the browser code at commit b581b4926502fc136764b3c5c3634da7fe29ec0b. These bytes must match the approved release. Packaging can change with the compressor or toolchain. Compare a second clean build using the same tools. A mismatch requires review.

| Item | SHA-256 |
| --- | --- |
| site.zip | `58c00ad5cde1b9ccd518876e98965e134db954a143a91c3c1f8de48fb1c88509` |
| site/index.html | `732daa5e2c83b7e67981b2fc3b8a50c2883728b9163b326cba134bf4cbb63752` |
| site/yawn-spend-offline.zip | `59f4930e5050f9418307713a565bfb686fb29b4458c67424fa8aa7deac0187c7` |
| on-device.html | `3d60de1399f3639a6536da82c16fa3c1d84302f8571637e22b205123b7305d0c` |
| inventory.json | `36c17d497888010012be38371d95060817a980328ea96ed024891f0062212aec` |
| withdraw.zip | `44edd165a1282cda0a8f0dff4fcd3e130bd93593fb4aa037c5ac65dc8607024d` |

For a downloaded copy, confirm the version under **What stays on my device?** Compare the archive before opening it, then the HTML before selecting any files. On macOS use `shasum -a 256 on-device.html`. On Windows use `Get-FileHash -Algorithm SHA256 on-device.html`. Use this record at an independently trusted Git revision or an operator-approved signed release record. A digest beside the download cannot establish authenticity. There is no signing service or automatic update channel in this release. An attacker controlling both the project and distribution could replace both records.

## Release procedure after separate authorization

1. Assign the owner as release and incident lead or designate an operator. Agree on a withdrawal contact and supported data policy. Review dependency notices, the scope of the privacy explanation, a real Safari and mobile smoke test, and accessibility evidence. Verify checks against the actual merge. Approve a specific digest, origin, incident process and audience. No confidential finance rollout on the strength of an AI review.
2. Use a new, dedicated [Pages Direct Upload](https://developers.cloudflare.com/pages/get-started/direct-upload/) Free project without a Git connection. No shared authentication, custom domain, analytics, injected scripts, HTML rewriting, Functions, billing, object storage or cookies. Check the operator and plan privately. Stop for costs or an unexpected hostname. Never reuse the demo project. Keep credentials out of builds, logs, arguments and commits.
3. Rebuild and check the inventory. Upload **only** reports/analyzer-release/site from a clean Wrangler tooling directory without Functions or configuration. The only entries are index.html, 404.html, _headers and yawn-spend-offline.zip. The dashboard can accept the reviewed site.zip. Never upload the parent, withdrawal package, release report, repository or local data. Verify Cloudflare actually applied [the header rules](https://developers.cloudflare.com/pages/configuration/headers/).
4. Check production and deployment URLs separately after propagation. Require trusted TLS, exact decoded HTML and ZIP, correct MIME types, no unexpected cookies or injections, denied framing, no-store, absent private routes and a real 404. Use synthetic charges only. Verify download and reopen, local evidence, Clear, no unexpected requests, mobile interaction and disabled scripting. Host error reporting and access logs are outside the app. Stop on any discrepancy.
5. Only with separate approval for a demo update, replace the loopback destination in the reviewed handoff with the exact approved HTTPS origin and validate all cross-origin links. Rebuild the demo separately and repeat [the homepage and rollback checks](static-decision.md). Never use a configurable query-string destination. Preserve the original first screen, never publish preview files and never expose a loopback URL.
6. Record source and deployment IDs, operator, UTC time, retained immutable copies and digests privately. Log out of temporary tooling. Rehearse each subsequent release on loopback. Repeat the frozen tests and check dependencies before replacing the recorded digests. Monitor provider changes and review updates at least monthly.

## Incident and recovery

For a wrong result, compromised asset, origin or privacy concern, stop promotion, isolate the issue and remove any live handoff. Preserve redacted version and incident metadata only. With a known good deployment, use [Pages rollback](https://developers.cloudflare.com/pages/configuration/rollbacks/) to the retained verified production ID. If none is safe, verify and unpack withdraw.zip separately. Its only entries are inert index.html, 404.html and _headers. Publish only this replacement under incident authorization, or disable the dedicated project. Check the root, both download and deployment-specific URLs, caches and all still accessible older versions. A new deployment does not revoke older deployment URLs. Remove unsafe accessible deployments under the incident procedure. Verify the demo still works.

Record the affected versions and warn users through an approved channel before re-enabling the analyzer. Downloaded copies and open tabs cannot be remotely recalled. Stop using affected files. Replace from a verified release, close old tabs and recheck original evidence. Restore only after independent correction review and a repeat of the release checks.

## Monthly cost model

As reviewed on 29 December 2026, [Pages static asset requests](https://developers.cloudflare.com/pages/functions/pricing/) are free and unlimited without Functions. The [Free project limits](https://developers.cloudflare.com/pages/platform/limits/) include 500 builds per month, 20,000 files and 25 MiB per asset. Direct Upload accepts 1,000 files by dashboard or 20,000 with Wrangler. Uploads, builds and retained deployments are separate limits. Verify account-specific limits, prior version retention and [free-service and acceptable use terms](https://www.cloudflare.com/terms/) again before publishing. Free service can be withdrawn. No commitment to sustained bandwidth, uptime or a perpetual price is inferred.

Assume one visit each, 10.641 MB of fictional demo assets per visit (all variants as a conservative illustration), one 6.540 MB compressed analyzer response and a separate 6.540 MB ZIP downloaded by 10% of visitors. Decimal GB. Actual cache, compression, visit frequency, reloads and media choices vary. The uncompressed analyzer page is 8.699 MB. Columns are incremental.

| Visitors | Demo GB | Analyzer GB | Offline GB | Combined GB | Static delivery USD |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 1.064 | 0.654 | 0.065 | 1.784 | 0 |
| 1,000 | 10.641 | 6.540 | 0.654 | 17.835 | 0 |
| 10,000 | 106.41 | 65.40 | 6.54 | 178.35 | 0 |
| 100,000 | 1,064.1 | 654 | 65.4 | 1,783.5 | 0 |
| 1,000,000 | 10,641 | 6,540 | 654 | 17,835 | 0 |

No cost allowance for staff, audits, user bandwidth or external support. Do not enable paid plans, Workers, Functions, storage, custom domains or metered integrations without a new decision. Verify hosting suitability with the provider before promoting high-volume downloads. A million visits is a scenario, not a load test.
