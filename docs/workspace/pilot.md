# Review two bills in a private local workspace

Use fictional data on a trusted single-user machine. The pilot runs a separate website on loopback. The [original dashboard](../workspace.md), public-facing home with its interactive glass artwork, CLI, simulations and local demo still use their original entry points. They cannot sign you into the pilot. Do not expose either server to a network or tunnel.

## Operator setup

Use Python 3.11 or newer on macOS or Linux. From `yawn/`, install the optional pinned wheels once and start the server.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r pilot/requirements.txt
.venv/bin/python -m pilot
```

Open [the pilot](http://127.0.0.1:8766/). First start migrates a separate SQLite database and creates four random passwords. Open `private/pilot/credentials.json` locally in a text editor. Do not paste it into a ticket, screenshot or terminal log. Use the corresponding owner or reviewer entry for each fictional business. Choose separate browser profiles for simultaneous identities. Tabs in the same browser profile share a login. Cookies on loopback can also reach other servers on the same host. Use only trusted local processes.

| Business | Owner | Read-only reviewer | Earlier | Later |
| --- | --- | --- | --- | --- |
| Aster Studio | aster-owner | aster-reviewer | [CSV](../../yawn/examples/pilot/aster.csv) | [XLSX](../../yawn/examples/pilot/aster.xlsx) |
| Birch Works | birch-owner | birch-reviewer | [CSV](../../yawn/examples/pilot/birch.csv) | [XLSX](../../yawn/examples/pilot/birch.xlsx) |

Stop with Ctrl+C. Start again with `.venv/bin/python -m pilot` to keep saved periods and sign in again. Add `--port 8767` if needed. For a fresh parallel test use a separate browser profile and run the following in a new shell. Keep the same directory and environment variable for a restart. Never run two processes on the same state directory.

```sh
export YAWN_PILOT_DIR="$(mktemp -d)"
.venv/bin/python -m pilot --port 8767
```

## Owner walkthrough

1. Sign in to Aster. The workspace starts empty. Download **Earlier CSV** and **Later XLSX** from the fictional example links, or select the files in `examples/pilot/`.
2. Choose the earlier file and **Preview export**. Check USD 522.00 against the five charges and printed row 7. Confirm the business and units, then **Save period**. North accounts for USD 280.15. One file cannot establish movement.
3. Reload, sign out and sign back in. Reopen the date range under **Saved periods**. Try [the disputed CSV](../../yawn/examples/pilot/disputed.csv). The printed USD 522.01 conflicts with the row sum of USD 522.00. Saving is held. Check the source with the issuer before correcting a mismatch. The prior revision remains usable.
4. Choose **Compare periods**, select the later workbook and preview it. Confirm the two exports cover the same accounts, provider aliases, filters and billing terms. Save. Only the owner can change data.
5. Try Birch in a different profile. The later workbook can go first. Add the earlier CSV with no printed control. Its EUR 240.00 is reported only. The workbook's EUR 210.00 matches the printed control. Slate fell by EUR 45.00 and Willow rose by EUR 15.00. A EUR 30.00 drop alone proves no savings.

## Reviewer walkthrough

Sign in as the Aster reviewer. The comparison shows USD 522.00 → 602.00. South rose by USD 100.00 while North and Harbor fell by USD 15.00 and USD 5.00. **Trace the figures** and expand both exports. South on row 3 rose from USD 100.00 to USD 189.75 on the matched Tuesdays. Row 6 adds USD 10.25 to that change. Ask for the rate and usage detail for South on those dates. The export alone cannot identify a workflow, model, owner or cause.

Choose **Download brief**. The plain text lists exact amounts, period dates, revision numbers, control status and source row references. Match the numbered providers to the displayed order. Names and aliases are omitted. If someone replaces a bill, reload before downloading. Treat the dates and amounts as sensitive. Reopen one period to export it alone.

## Corrections and deletion

- Repeating the same accepted projection leaves one copy. A correction must match the exact dates and currency. Preview shows what it will replace. A successful replacement discards the old evidence and advances the revision. Cancellation, a failed check or an interrupted write leaves the accepted result usable.
- Two periods are the limit. To restart with another pair, the owner selects **Delete workspace data**, reviews the listed revisions and amounts, checks the confirmation and submits. Other businesses keep their data. An old preview cannot restore deleted rows. Reopen as the reviewer to check the empty state.
- Deletion removes saved billing records from the active database. Accounts, sessions, a version counter, original exports, already displayed pages, downloaded briefs and any external backups can remain. Close tabs and dispose of downloads separately. For complete local teardown, stop the process and remove only the dedicated disposable pilot directory after checking its location. Never remove the parent `private/` directory. There is no forensic erasure guarantee.

## Input contract

One UTF-8 comma CSV or one values-only XLSX worksheet named **Charges**, **Daily charges** or **Sheet1**. Use a single header on row 1 and one charge per row. Column order can vary. The [daily charge reader](../../yawn/opportunities/intake.py) recognizes a small set of aliases. Extra, ambiguous and missing columns require a corrected copy. Source rows include the header in their numbering.

```csv
date,provider,amount,currency
2026-02-02,North,48.25,USD
,Total,48.25,USD
```

- Include the last row only for a printed total. Leave its date blank. A match verifies addition only. Missing controls leave a reported amount. A disagreement prevents saving. Payment status is always unknown. Use the [offline invoice review](ordinary.md) for signed payments, adjustments, tax, mixed roles or richer workbooks.
- Use short nonpersonal provider aliases and plain nonnegative major-unit decimals with at most 15 whole and 12 fractional digits. No formulas, prices in cents, subtotals, rebates, credit or payment rows. Common summary labels are held. An alias cannot prove what a row means. Never create a control or fill a missing day to obtain a passing check.
- Limit each file to 1,000,000 bytes and 500 charge rows, up to 100 providers. Include every completed UTC day between the first and last supplied date. Duplicate identical records require review. The underlying [workbook limits](ordinary.md#runtime-and-extension-points) also apply.
- Compare non-overlapping intervals of equal calendar length with one matching three-letter currency. There is no currency conversion. The [existing driver engine](../../yawn/opportunities/drivers.py) uses integer trillionths and compares bounded daily examples only for aligned weekdays. Absence is distinct from measured zero. Filters, missing boundary dates, missing records on represented days and alias meaning remain the owner's responsibility.

See [verification, data boundaries and go-live checklist](../research/pilot-readiness.md).
