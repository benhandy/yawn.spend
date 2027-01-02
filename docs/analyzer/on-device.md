# Review your AI bill on this device

The [public tour](https://yawn-spend-demo.pages.dev/) uses fictional data only. The previous analyzer release is withdrawn. Close old tabs and stop using earlier downloads. Use synthetic files with the new [local browser candidate](../browser-release.md). It needs no visitor account or upload. Read the [data and threat model](browser-trust.md).

## First minute

Choose **Try fictional bills** to compare two known Aster Studio periods without a download. See the net change, the largest movement and an offset. Follow the total to its source. Open **See charges**, then choose a provider and a dated reference to verify the rows. The brief identifies the example. **Review my files** clears it before opening the picker. The example cannot be saved as a business review or compared with another file.

Choose one fictional export for a budget check. To compare two, use equal numbers of days, the same currency and the same scope. For January and February, use matching windows from the source. Never trim out charges to force a match. **Check budget** explains how current the evidence needs to be before you enter anything. A stale open cycle can still show a recorded overage. It cannot support a live estimate.

The Pages candidate and its identical local test copy use [bounded readers](browser-runtime.md). Keep the research edition private. Originals stay on the device. A downloaded review contains unencrypted source data.

For a three-period synthetic review in either edition choose [February CSV](../../yawn/examples/enterprise-v1/previous.csv) and [March CSV](../../yawn/browserdesk/fixtures/march.csv), confirm the same coverage and check USD 312,000. The March CSV mirrors all 86 rows of the fictional workbook. Save and reopen or choose Compare next period, then select [the next 28 days](../../yawn/examples/enterprise-v1/next.csv) and expect USD 291,000. Never use the March CSV and March workbook together as two periods.

## A five-minute rehearsal

1. Open **on-device.html** in a trusted browser. You can disconnect first. Choose [February CSV](../../yawn/examples/enterprise-v1/previous.csv) and [March XLSX](../../yawn/examples/enterprise-v1/current.xlsx) together. File order does not matter. Only confirm if both exports represent the same accounts, services and charge types.
2. Expect USD 312,000 for 1–28 March, up 64,000. Choose **See charges**. South rose 78,000. The two other providers offset part of that rise. Compare row 50 of each export. The difference between the two 17ths was 18,000. Check usage and rates before attributing cause.
3. Open **Finance brief**. **Download summary** gives you a short decision record without a full ledger. Use **Full evidence** or print for all charge rows, even if you filtered the table. Treat both versions as sensitive.
4. Use **Save for next month** only if you want a local copy. The unencrypted .yawn file contains the original exports, including hidden or unused fields. It excludes invoice attachments, budgets and simulations. Open it again and reconfirm the scope. **Compare next period** with [the third bill](../../yawn/examples/enterprise-v1/next.csv). The new pair is March and the 28 days through 25 April. USD 291,000 is a decline of 21,000. Its cause is unknown.
5. **Clear** drops the review and plan and stops the worker. A failed replacement leaves the last accepted review intact. Clear cannot erase your original files, downloads, printed pages, operating system memory or backups.

## Bring compatible evidence

- One export per period, at most two. Normally each is limited to 1,000,000 bytes. The standard reader accepts 500 daily charges. [Supported native AWS, FOCUS and Azure monthly readers](browser-intake-update.md) accept up to 4,096 records per file for saved reviews, paired exports or gzip. [One standalone native CSV](browser-scale.md) can contain 12,000 records and 4,000,000 bytes. For larger files within this allowance keep the original, print the summary and download a complete TXT record. Generic files need a single header with date, provider, amount and currency, plus an optional final Total. Download the example inside the file guide. Use UTF-8 CSV or TSV, a flat JSON array, or a single values-only XLSX sheet named Charges, Daily charges, Daily costs or Sheet1 (8 MB expanded parts). Use .csv.gz, .tsv.gz or .json.gz for one gzip member with the same compressed and expanded byte limit.
- Selected single-scope AWS CUR, Azure MCA actual cost, FOCUS, service statements and complete ungrouped daily OpenAI or Claude API cost responses have dedicated readers. See the [native fixtures](../../yawn/evaluation/native93/example) and [provider examples](../../yawn/evaluation/multi95/example). Product names alone cannot establish compatibility. PDFs, signed adjustments, multi-service allocations, multipart exports and unsupported layouts stay out of this workflow.
- For [eligible AWS costs](../../yawn/evaluation/invoice94/example) or Azure costs, use **Check invoice** with the matching uncompressed invoice JSON up to 200,000 bytes. Only the latest period is checked. The AWS example leaves USD 2,400, Azure leaves USD 9,000. Both are pretax differences to investigate. Invoice tax and differences never get added to usage. A matching amount alone cannot establish identity, authenticity or payment.
- Use the underlying source to resolve holds. Keep every date. Never pad missing evidence with zero, strip credits to make an unsupported ledger pass or round a discrepancy away. Compare equal numbers of complete, nonoverlapping days. The app checks known identities. You still need to confirm scope. A provider appearing in only one file has no confirmed activity level in the other.
- **Check budget** is a snapshot using the device's UTC date, a confirmed full scope, USD daily totals expressible in cents and the actual cycle end. The 95% threshold concerns recorded spend. Estimates and their crossing dates are conditional. Refresh evidence through yesterday and check again after any correction. Closed or stale periods do not yield a live warning. No polling, background alerts, enforcement or bank connections.
- **Agent capacity** models one complete workload log against one dedicated credit pool. It cannot run jobs, verify a contract or change a bill. Use the [team demo](../demo.md) for scheduling, permissions and shared history.

## What runs locally

The page embeds the mark, font, Python runtime and an explicit list of project modules. A dedicated worker runs the existing Python parsers and financial engine. Only the clock function is extracted from operations. The CLI transport import is omitted. The pinned Pyodide module factory is linked into the classic worker for file-origin compatibility. Browser code formats decimal strings without converting money to floating point. A 30-second job timeout bounds waiting. This is not a hard process memory limit.

The content policy denies connections, external resources, form submission and plug-ins. Only pinned script and style text, embedded font and image bytes, local blob workers and WebAssembly are enabled. The worker reads packaged bytes through a two-entry virtual loader. There is no service worker, analytics SDK, file server, background sync or persistent session. No remote dependency is needed to open the file. The .yawn format is a source container, not proof of origin. Results are recalculated every time.

Use a trusted copy, OS and browser profile. Browser extensions, crash recovery, print services and synced folders can retain data. A malicious replacement HTML file could also replace its own policy. Compare the SHA-256 with a separately trusted record. Do not host this file inside the demo or workspace. Distribution to others needs independent review of packaging, updates, mobile file handling, runtime and input limits, plus owner approval.

## Rebuild and verify

Maintainers need Python 3.13, Node 24 and npm. Run at `yawn/` in a clean checkout. Only the build and test setup need internet access.

```sh
npm ci --prefix browserdesk --ignore-scripts --no-audit --no-fund
python3 -m browserdesk.build
python3 -m unittest browserdesk.test_engine
npm install --ignore-scripts --no-audit --no-fund --no-save --package-lock=false playwright@1.62.1 axe-core@4.14.1
./node_modules/.bin/playwright install chromium
node browserdesk/check.cjs
```

Open reports/on-device.html. The builder verifies five pinned runtime assets and emits a digest. Compare bytes under the same toolchain. Compression can vary between platforms. Licenses and upstream source locations are embedded under **What stays on my device?** The [lockfile](../../yawn/browserdesk/package-lock.json) is independent of the public build. Never deploy the reports directory.

CI runs the finished file offline against CPython responses, explicit amounts, error states, accessible names and three-period journeys. The Worker comparison checks runtime parity. It cannot independently validate the shared arithmetic. The original blind AI exercise used independently prepared synthetic inputs and expected values. All 13 eligible amounts matched exactly, all 19 invalid inputs held. Subsequent fixes retained these results on the same panel. This provides no evidence of human adoption, time savings or compatibility with all real-world billing products.
