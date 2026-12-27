# Decision requested · anonymous example only

**Hold external publication until the owner authorizes it.** A private workspace, managed identities and live financial data are excluded. No external project was created.

Propose a dedicated [Cloudflare Pages Direct Upload](https://developers.cloudflare.com/pages/get-started/direct-upload/) project on the Free plan. Request exactly `yawn-spend-demo.pages.dev` and stop if unavailable or already in use. No domain purchase, custom DNS, Git integration, Workers, Functions, analytics, pixels, payment, mailing list or real registration. The name is unreserved. The operator must verify the correct account, provider terms and infrastructure log handling. [Static asset requests](https://developers.cloudflare.com/pages/functions/pricing/) have no request charge. Spend ceiling USD 0. Operator time and privacy review still need an owner.

## Rebuild without publishing

Use a clean checkout of the exact approved tree. Install the pinned project and [browser prerequisites](home-film.md), with OpenSSL on PATH. The second browser command exercises the self-contained site on loopback. Keep the ZIP and checksums in a release record outside the directory that will be served.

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

Candidate SHA-256 is `457e4eafeeff06c3b7c49f2ac71c9fe3c8a4682350addf3c5991b3c1ce5089d2`. Stop if anything differs, including origin or policy. A different hostname needs a clean rebuild, fresh verification and a renewed release decision. Never upload a test-origin build, source checkout, evidence report, local data, controller kit or previous archive.

## Operator procedure after explicit approval only

Require a named operator with restricted Pages credentials and a reviewed Wrangler installation. Check the operator and account in a private console. Create a new empty project only if the name is available. Stop if the actual assigned hostname differs. With the inspected build directory unchanged, verify the archive again, then use Direct Upload. These commands have not been executed.

```sh
wrangler whoami
wrangler pages project create yawn-spend-demo --production-branch main
wrangler pages project list
# Confirm the assigned hostname, operator, free plan and incident contact before continuing.
python -m public.rehearse --built
echo '457e4eafeeff06c3b7c49f2ac71c9fe3c8a4682350addf3c5991b3c1ce5089d2  reports/demo.zip' | shasum -a 256 -c -
wrangler pages deploy reports/demo --project-name yawn-spend-demo --branch main
```

Keep the deployment ID, hash and timestamp. Verify HTTPS, canonical names, sitemap and social metadata, [extensionless links](https://developers.cloudflare.com/pages/configuration/serving-pages/), top-level 404s, HEAD, valid and invalid media ranges, content types and [headers](https://developers.cloudflare.com/pages/configuration/headers/). Test the cursor, reduced motion, captions, navigation, citations, brief and Back in desktop and mobile browsers. Check that the account link explains unavailability, private paths return 404, no upload controls exist, no cookies are set and network traffic stays on the reviewed origin. Hosting infrastructure may handle request metadata. The app includes no tracking. Require an owner-approved privacy notice and incident contact before release.

For any mismatch, stop sharing, withdraw the affected release and verify both the production and deployment-specific addresses. **First release** has no live predecessor. Withdraw the dedicated site using the provider dashboard under the approved incident procedure, including the deployment URL. Do not assume a local ZIP was ever live. **Later releases** use [Pages rollback](https://developers.cloudflare.com/pages/configuration/rollbacks/) to the previously approved production deployment. Recheck the manifest, security policy, caches and routes and record the incident. Old downloaded copies are outside site control.

The [local rollback drill](demo-release.md) switches between independently pinned versions of the same origin. It cannot establish CDN behaviour, identity of an approver, successful withdrawal or cache expiry on a real host.
