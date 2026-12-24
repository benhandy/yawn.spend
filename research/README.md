# Founder desk

Start with [the investment decision](../docs/customer81/decision.md) and [the locked gates](../docs/customer81/scorecard.md). This offline kit is for fictional rehearsal. Opening it never starts a research programme.

From a clean checkout with Python 3.13 and Node 24, run the following.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r research/requirements.txt
.venv/bin/python research/build.py
```

Open **reports/founder.html** directly. Use **Load ten examples** to see why neither commercial case qualifies. Review objections before changing a grade. Use **Field guide** to print the interview, disclosure or task sheet separately. Keep the facilitator key out of unaided tasks. **Economics** includes costs even for a free tool. Zero out avoided expenditure first.

## Verify

```sh
npm install --ignore-scripts --no-audit --no-fund --no-save --package-lock=false playwright@1.62.1 axe-core@4.14.1
./node_modules/.bin/playwright install chromium firefox webkit
node research/model-check.cjs
node research/economics-check.cjs
python3 evaluation/workbook81/verify.py
for engine in chromium firefox webkit; do node research/check.cjs reports/founder.html "$engine" || exit 1; done
```

Run `python3 demo.py --tour` for the fictional browser review. Run `python3 demo.py` separately for the authenticated team rehearsal. Use a disposable fresh checkout for automated writes. Generate the [workbooks and evidence](../evaluation/workbook81/README.md) for the matching UTC day, then use the loopback URL printed by the team launcher.

```sh
node enterprise/validation_check.cjs "$URL"
node research/matched.cjs "$URL" "$OUT/packet" "$OUT"
```

The second command depends on the completed Cedar practice from the first. It checks a rejected duplicate, an unconfirmed correction, an accepted revision and the downloaded decision. The figures in the fixed exercise remain illustrative. The rolling source dates can differ. Stop if the UTC day changes during the exercise.

## Boundaries

* Only trusted versioned sources are packaged. No participant Markdown, dynamic templates, remote scripts or third-party services. The single file has content hashes for its scripts and styles and denies network connections. It is outside the public build and enterprise routes. No customer data path, cookies, database or web storage is required.
* Use a fresh local browser profile. The desk keeps ten fixed fictional slots in memory. The stopwatch is manual and excluded from export. Export creates plain JSON. Only import your own unchanged file. Shape checks reject extra fields and mismatched slots. This does not authenticate a file. Never encode actual research here. Do not enter customer billing, identity or contact data.
* Withdrawal clears the slot's observations. Clear or erase deliberately, close the tab and remove exported copies, prints, trash and backups separately. Browser session recovery, shared devices, extensions and operating system traces are outside these controls. A reload loses unexported work. The real study requires separate approval, custody, consent and retention arrangements in the [trust sheet](../docs/customer81/trust.md).
* The desk cannot demonstrate a buyer's interest or grant a pilot. All ten records, including disconfirming ones, exercise the scoring rules. Real evidence counters describe this round only and are fixed at zero or unknown.

Design references checked 24 December 2026 include [OWASP on local storage](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html#local-storage) and [MDN on content security policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP). These controls have no independent assurance.
