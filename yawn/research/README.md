# Founder desk

Start with [the investment decision](../../docs/research/customer81/decision.md) and [the locked gates](../../docs/research/customer81/scorecard.md). This offline kit is for fictional rehearsal. Opening it never starts a research programme.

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
* Withdrawal clears the slot's observations. Clear or erase deliberately, close the tab and remove exported copies, prints, trash and backups separately. Browser session recovery, shared devices, extensions and operating system traces are outside these controls. A reload loses unexported work. The real study requires separate approval, custody, consent and retention arrangements in the [trust sheet](../../docs/research/customer81/trust.md).
* The desk cannot demonstrate a buyer's interest or grant a pilot. All ten records, including disconfirming ones, exercise the scoring rules. Real evidence counters describe this round only and are fixed at zero or unknown.

Design references checked 24 December 2026 include [OWASP on local storage](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html#local-storage) and [MDN on content security policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP). These controls have no independent assurance.

## Round 82 · Use a different form with each method

Start with [fieldwork and approval](../../docs/research/productivity82/fieldwork.md). The desk is still **fictional only**. Use Practice and Results for the [paired study](../../docs/research/productivity82/protocol.md). Old tasks preserves the previous identical-data exercise and separate result keys. Do not pool the two rounds.

1. Build the desk as above. Review the [facilitator cards](../../docs/research/productivity82/cards.md). Prepare the [four packets](../evaluation/workbook82/README.md) for the first session’s UTC day. Withhold all keys and unreleased files. Verify the assigned method, form and cutoff.
2. Create a separate clean checkout for each product arm. The following example uses a unique directory from a reviewed, committed revision. Start it in a separate terminal and keep that directory for the repeat session.

```sh
study=$(mktemp -d)
git -C .. archive HEAD | tar -x -C "$study"
(cd "$study" && python3 demo.py --study --no-browser)
```

3. From the original checkout set URL to the printed loopback address including /demo/ and run `node research/prepare.cjs "$URL"` once. This checks the single Aster bill, records the prior Cedar close through owner actions, saves the common investigation and checks the next cycle as reviewer. It refuses the ordinary guided demo. Confirm the same starting information in every other method and log setup effort. If preparation is interrupted, stop and use another fresh copy. Do not wipe other demo work.
4. Restart that copy with the same command inside its directory for repeat review. No clock changes. Use the preserved Cedar brief for the dated exercise. This is an isolated demonstration with a shared local role switcher. Use only fictional exports.
5. Practice has one time record per slot, assigned method and step. Start on instruction release. Pause for a passive tool wait. Stop records rounded active and elapsed seconds from a monotonic clock. Changing task while timing records an interruption. For a moderator break or system sleep mark the attempt interrupted. Fill the missing counts. Export deliberately before closing. Import only your own compact fictional JSON, up to 128 KiB. Clear step is for training resets only.
6. Results shows the eight targets even when timing is unavailable. Slots 9 and 10 are separate controls. Load timing example replaces the whole rehearsal after confirmation. Its fixed numbers intentionally include a slower outcome, an incorrect attempt and conflicting percentage and absolute targets. They come from no person or software measurement.
7. Check the experiment with `node research/productivity-check.cjs` and `python3 evaluation/workbook82/forms.py`. The integration test `python3 scripts/check_demo.py` creates a disposable archive and checks both local modes. Run [the investment review](../../docs/research/productivity82/proposition.md) before considering real recruitment.
