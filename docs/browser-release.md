# Browser analyzer · release decision and operator guide

**Hold for withdrawal verification.** The [public tour](https://yawn-spend-demo.pages.dev/) uses fictional data. The previous analyzer preview was paused during its withdrawal drill. Stop using 1.1.0-rc.5. Close open tabs and discard the previous software download. Keep original evidence separate. The new desktop candidate is local only. No source merge authorizes publication.

On 30 December 2026 the project returned the inert notice at the root. Two previously visited URLs still returned the old software archive with HTTP 200 and the exact prior SHA-256, despite no-store. A validator for the old archive returned 304. A fresh query and the retired deployment returned 404. This is a distribution failure. It prevents a new release until resolved. The [earlier verification record](analyzer/browser-validation.md) covers the preceding build.

## Browser only

One static document includes the restricted engine. No software ZIP, update service, account, analytics or backend. The browser can process evidence after disconnection until the page is closed or refreshed. The user can still export a summary, full evidence or the unencrypted source file. The latter contains original billing data. Clear cannot remove files from disk.

Only three entries belong in site.zip. They are index.html, 404.html and _headers. The operator retains an identical on-device.html for offline tests, the inventory and a separate withdrawal archive. Never upload the enclosing folder or publish the research edition. Anyone can save a page. No mechanism here can revoke a saved copy or an open tab.

## Build, inspect and rehearse

Use a clean checkout, Python 3.13, OpenSSL and the [pinned npm and browser setup](analyzer/on-device.md). At `yawn/` run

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

The HTTPS rehearsal starts two temporary ports. It uses a local certificate, pins its public key in an isolated Chromium process and trusts the test certificate in the local Python checks. Only the isolated Firefox and WebKit test contexts ignore the local certificate error. These tests do not verify real DNS, a public certificate or CDN behavior. The harness runs the synthetic browser journey before and after two complete withdrawal and restoration cycles. In each of five states, 14 paths are checked with uncompressed GET, gzip GET and HEAD. The in-memory switch replaces the body, compressed representation and policy together. The Chromium test also keeps the same tabs across transitions and compares responses on reload and fresh visits. There is no external control route.

## Test on another device

After verifying the release, run `python3 -m browserdesk.device` once in a clean build directory. Run `node browserdesk/device.cjs` for the offline regression. Keep reports/device-check.html **outside** every upload. This test copy contains the offline analyzer with one additional pinned script, fictional bills and a simulated download destination. Open it directly in a browser, tap **Run check** and record the seven results or the first incomplete step. Record a document preview that cannot run scripts as an unavailable browser test.

Use the actual release for the [manual return visit](analyzer/browser-validation.md#reproduce-the-change) on each target. Record device, OS, browser, exact artifact digest, cold and repeat times and last successful step. Check cancellation, background and resume, reload, the system picker, download destination and saved review reopening. Include a wrong file and verify the previous brief survives. A diagnostic pass alone cannot confirm system file handling or memory limits.

## Desktop coverage

Run `node browserdesk/desktop.cjs reports/analyzer-release/on-device.html chrome` with installed Chrome. Repeat with `msedge` on Windows. This exercises the browser picker event, real downloads and reopening. It cannot certify OS dialogs, extensions, policies or device trust. Record actual browser versions. Keep Safari outside advertised support until independently verified with native file handling. Existing small-screen tests remain regressions. Phones are outside this release.

## Candidate 1.1.0-rc.6

Local SHA-256 record from browser source b903ef4bd1ee8ec5365b5e57fdcc726090dd9952. The reference builder used CPython 3.13.2, zlib 1.2.12, Node 23.7.0 and npm 10.9.2 on macOS. Rebuild from the final reviewed merge with matching tools and compare all bytes. Different compressors can change output. Investigate any mismatch. Verify this record through a trusted source revision. A checksum alone cannot authenticate a publisher.

| Item | SHA-256 |
| --- | --- |
| site.zip | `49c7d6e3c769eef92fc5d6cbb7765abde554b6dfc98929a783a402a5d75d7384` |
| site/index.html | `7399857bc28c5e55c80831aa63f9634f396a37865ae6ef129bf99751c4734c44` |
| site/404.html | `056208f21564023be71bdbfe124879d3a9da97cae62c602bb9be9e6f8b05cffd` |
| site/_headers | `fa0cd012fb8e1b31076c634491c0c3b96b33bb77f98e496826311fed20db07e9` |
| on-device.html | `7399857bc28c5e55c80831aa63f9634f396a37865ae6ef129bf99751c4734c44` |
| inventory.json | `ef5143ecf41897f7f8b024af876903439ac22e96e81e9f566eaee62eb98b325d` |
| withdraw.zip | `44edd165a1282cda0a8f0dff4fcd3e130bd93593fb4aa037c5ac65dc8607024d` |

## Confirm the earlier withdrawal

Use the private deployment ledger. Check the project label and every deployment prefix against the full IDs. Account for any other reachable aliases separately. The following diagnostic uses curl with normal certificate verification, no login, no redirects and only GET and HEAD. Pass space-separated prefixes for each group. Supply the retired candidate and both pause deployments for the original incident. Keep the JSON local.

```sh
python3 -m browserdesk.withdrawal "$PROJECT" --retired "$OLD" --paused "$PAUSE1" "$PAUSE2" > observation.json
```

- Expect 56 observations for the original four hosts. A nonzero exit or incomplete record keeps the hold. Require the exact paused HTML, security headers, a 404 for the former ZIP with the same inert bytes and a deployment-missing response for the retired host. The two index aliases must redirect only to their checked root equivalents on paused hosts.
- Repeat from independent authorized networks and at separated times. Inspect UTC, response status, hash, cache status, age and Cloudflare request IDs. A 200 on the former ZIP, a partial response, a 304 reusing the old validator, a transport error or a different response all require investigation. A fresh query cannot clear a failure at a previously used URL. One location cannot establish global removal.
- [Cloudflare describes per-location asset retention of up to a week](https://developers.cloudflare.com/pages/configuration/serving-pages/#asset-retention). Recheck after the retention window. Time alone never clears a hold. Escalate persistent responses privately with redacted request IDs under owner authorization. Build cache clearing, deployment deletion and a successful replacement are insufficient proof. Do not change other projects or zones.

## Release procedure after separate authorization

1. The repository owner [@benhandy](https://github.com/benhandy) controls release, withdrawal and restoration. Confirm [private reporting](../.github/SECURITY.md), response availability, Free plan, deployment inventory and [dependency review](analyzer/browser-runtime.md). Preserve the hold while any old executable remains reachable. Require explicit approval for the digest, isolated project, desktop scope, audience and live withdrawal rehearsal. No automatic deployment or delegation.
2. Use the existing isolated Pages Direct Upload project only. No Git connection, Functions, analytics, DNS changes or accounts. Record the prior safe pause and verify retained operator bytes first. Upload only the checked three-entry site archive or its exact site tree using the [appropriate upload method](https://developers.cloudflare.com/pages/get-started/direct-upload/). Inspect the effective [headers](https://developers.cloudflare.com/pages/configuration/headers/).
3. On both the canonical and deployment hosts verify trusted TLS, decoded HTML, all response protections, no unexpected cookies or injections, real 404s, previous URLs and missing private routes. Reject any app archive. Exercise the fictional pair, citations, TXT exports, saved sources, reopen, held replacement, third bill and Clear. Check for unexpected requests and retained data.
4. During an explicitly approved drill, warm both hosts and query variants, switch to the exact withdrawal package and retire only the authorized superseded test deployment. Preserve response validators and test them after the switch. Recheck fresh and returning clients, including old aliases and prior query strings. The legacy diagnostic covers rc.5. Add each new deployment and test its own ETags and warmed paths independently. Keep the service paused on a failure. Require fresh approval after an incident.
5. Restore only approved bytes within the authorized drill after every check passes. Repeat step 3. Record the times, scope, deployment IDs and observations, then log out of temporary tooling. Keep the demo independent. Any demo handoff requires separate approval and the full [homepage checks](home-film.md). Review dependencies at least monthly while distributing.

## Incident and recovery

The owner makes the stop decision. There is no staffed response SLA. If the owner cannot respond and no substitute is explicitly authorized, defer launch. Maintain a private release record with the approved artifact hashes, commit, UTC time, operator, project and production and deployment URLs, last safe deployment ID, prior exposed IDs and last drill result. Retain verified copies of both archives outside the hosting account. Recheck after any account change. Keep tokens and customer evidence out of the record.

1. **Stop.** Treat a plausible financial misstatement, unexpected transfer, tampered response or affected runtime as urgent. Freeze promotion. Do not ask for a real bill. Identify the affected versions with synthetic examples and the record above.
2. **Contain.** Follow the rollback or withdrawal procedure below. Verify root, query variants, missing routes, download and old deployment URLs in a clean browser. If any unsafe version remains available, keep the incident open. The withdrawal page must return no analyzer code and the former ZIP route must return 404.
3. **Recover.** Correct, re-review, rebuild from a clean commit, verify against the approved manifest and replay both operator archives over local HTTPS. Require new owner approval before restoring. Confirm delivery with synthetic data, review all still-accessible URLs, record actual outage and remediation times, publish an approved version notice and repeat the affected financial checks. A local drill provides no CDN recovery-time guarantee.

For a wrong result, compromised asset, origin or privacy concern, stop promotion, isolate the issue and remove any live handoff. Preserve redacted version and incident metadata only. Use only a verified pause deployment or separately verify and unpack withdraw.zip. Never roll back to rc.5. Its only entries are inert index.html, 404.html and _headers. Publish only this replacement under incident authorization. Check the root, both download and deployment-specific URLs, caches and all still accessible older versions. A new deployment does not revoke older deployment URLs. Remove unsafe accessible deployments under the incident procedure. Verify the demo still works.

Record the affected versions and warn users through an approved channel before re-enabling the analyzer. Downloaded copies and open tabs cannot be remotely recalled. Stop using affected files. Replace from a verified release, close old tabs and recheck original evidence. Restore only after independent correction review and a repeat of the release checks.

## Monthly cost model

As reviewed on 29 December 2026, [Pages static asset requests](https://developers.cloudflare.com/pages/functions/pricing/) are free and unlimited without Functions. The [Free project limits](https://developers.cloudflare.com/pages/platform/limits/) include 500 builds per month, 20,000 files and 25 MiB per asset. Direct Upload accepts 1,000 files by dashboard or 20,000 with Wrangler. Uploads, builds and retained deployments are separate limits. Verify account-specific limits, prior version retention and [free-service and acceptable use terms](https://www.cloudflare.com/terms/) again before publishing. Free service can be withdrawn. No commitment to sustained bandwidth, uptime or a perpetual price is inferred.

The reference document is about 8.75 MB before compression. At 1,000 full responses without compression, the analyzer alone would transfer roughly 8.75 GB. There is no separate hosted app download. Actual traffic depends on compression and reloads. Staff, audits and user bandwidth are excluded. Recheck Free limits before release. Paid services and metered integrations require separate approval.
