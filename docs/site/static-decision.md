# Fictional demo · public release record

Run the commands in this guide from `yawn/`.

[Open yawn.spend](https://yawn-spend-demo.pages.dev/) on the dedicated [Cloudflare Pages Direct Upload](https://developers.cloudflare.com/pages/get-started/direct-upload/) Free project. Owner authorization covered the anonymous fictional demo. No custom domain, DNS change, Git integration, Worker, Function, sign-up, tracking script or upload service. Neither the [offline analyzer](../analyzer/on-device.md) nor any private application is served. A source merge does not deploy this site.

## Release history · 29 December 2026 UTC

| Production deployment | Source | ZIP SHA-256 |
| --- | --- | --- |
| 1f709fe4-0958-437c-89b6-02316a0f3b49 | b793382bc0e062b4f67e82542c621e10a1651cec | 4aaa3b50c1c47ed738910eabbb3698b0432b3b373f3511d672ea08b044cca9d5 |
| 09af3cca-1c57-443e-97f7-afca083e3d36 | 18928b07570fbdd6f06b0d8133d075bc718e1c1e | 8de599ecff4e5d84fc6c6a2894e1939d391cce87a63d5983e0af0d895c92b4d1 |

The original player relied on media seeking by range. On Pages both valid and unsatisfiable range probes returned the whole object with HTTP 200. End failed in a real browser. The standalone profile now imports only the selected clip as a first-party module on demand, then plays a local blob. Playback waits for the complete clip. The raw movies remain for fallback. Only media can load blob URLs. Other pages restrict media further. The hero, mark, movie bytes, controls and connect-src 'none' stay intact.

After propagation, the public hostname and the deployment hostname each matched 42 expected bodies including the error page. The remaining file configures headers. The edge returns no-store on 404. Private routes and the analyzer returned 404. HTTP redirected to HTTPS. No explicit HSTS response header was observed. Cloudflare adds network error reporting headers and may process request metadata under its [privacy policy](https://www.cloudflare.com/privacypolicy/). An application with no tracker still depends on its hosting provider.

Chromium, Firefox and WebKit completed the production navigation, film and keyboard checks. Physical mobile hardware, external assistive technology, human comprehension and a real production rollback remain unverified. Redirects and cached copies can briefly differ between locations during an update. Verify again after convergence.

## Cost boundary

[Static asset requests](https://developers.cloudflare.com/pages/functions/pricing/) currently carry no request charge. One cold load of every file per visitor, including all variants, gives this conservative traffic illustration. A usual visit loads fewer files. The archive, at 8,649,077 bytes, contains 10,641,048 uncompressed bytes including the header configuration.

| Visits per month | Modeled data at 10.64 MB per visit | Static request cost |
| ---: | ---: | ---: |
| 100 | 1.064 GB | USD 0 |
| 1,000 | 10.64 GB | USD 0 |
| 10,000 | 106.4 GB | USD 0 |
| 100,000 | 1,064 GB | USD 0 |

No purchased domain, managed storage or account backend. Local calculations generate no hosting requests. Figures exclude operator time, users' connectivity and future changes in provider terms. Recheck [Pages limits](https://developers.cloudflare.com/pages/platform/limits/) including 25 MiB per file and 20,000 Free files before updating. Do not add metered services.

## Rebuild without publishing

Use a clean checkout of the exact approved tree. Install the pinned project and [browser prerequisites](../home-film.md), with OpenSSL on PATH. The second browser command exercises the self-contained site on loopback. Keep the ZIP and checksums in a release record outside the directory that will be served.

```sh
set -eu
test -z "$(git status --porcelain)"
unset YAWN_APP_ORIGIN
export YAWN_SITE_PROFILE=demo
export YAWN_SITE_ORIGIN=https://yawn-spend-demo.pages.dev
python -m public.build
python -m public.archive
python -m public.rehearse --built
shasum -a 256 reports/demo.zip
(cd reports/demo && find . -type f -exec shasum -a 256 {} \; | LC_ALL=C sort -k2)
```

Candidate SHA-256 is `8de599ecff4e5d84fc6c6a2894e1939d391cce87a63d5983e0af0d895c92b4d1`. Stop if anything differs, including origin or policy. A different hostname needs a clean rebuild, fresh verification and a renewed release decision. Never upload a test-origin build, source checkout, evidence report, local data, controller kit or previous archive.

## Updates after approval

Use restricted Pages credentials and reviewed Wrangler tooling. Confirm the existing project and account privately. Stop for any discrepancy. Rebuild in isolation, verify the ZIP digest against the independently approved record, rehearse rollback and compare the extracted file list and bytes against the directory. Never store credentials or publish logs. For an authorized update, deploy only the inspected directory from a clean tooling location without Functions or project configuration.

```sh
wrangler pages deploy "$VERIFIED_DIRECTORY" --project-name yawn-spend-demo --branch main --commit-hash "$VERIFIED_COMMIT"
```

Keep the deployment ID, hash and timestamp. Verify HTTPS, canonical names, sitemap and social metadata, [extensionless links](https://developers.cloudflare.com/pages/configuration/serving-pages/), top-level 404s, HEAD, valid and invalid media ranges, content types and [headers](https://developers.cloudflare.com/pages/configuration/headers/). Test the cursor, reduced motion, captions, navigation, citations, brief and Back in desktop and mobile browsers. Check that the account link explains unavailability, private paths return 404, no upload controls exist, no cookies are set and network traffic stays on the reviewed origin. Hosting infrastructure may handle request metadata. The app includes no tracking. Keep a named operator and incident contact for updates. Sign out of temporary tooling after verification.

For any mismatch, stop sharing, withdraw the affected release and verify both the production and deployment-specific addresses. If no safe version exists, withdraw the dedicated site including deployment URLs under the approved incident procedure. For a known safe predecessor use [Pages rollback](https://developers.cloudflare.com/pages/configuration/rollbacks/) to the previously approved production deployment. Recheck the manifest, security policy, caches and routes and record the incident. Old downloaded copies are outside site control.

The [local rollback drill](demo-release.md) switches between independently pinned versions of the same origin. It cannot establish CDN behaviour, identity of an approver, successful withdrawal or cache expiry on a real host.
