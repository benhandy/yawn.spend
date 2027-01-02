# Can a controller reissue the next brief?

This is a short, separate feasibility exercise using fictional bills. Its question is whether a controller can return, trace a material change and leave a correct, checkable brief in each method. It cannot establish retention or commercial value. Keep the [long study](../productivity82/protocol.md), [commercial gates](../customer81/scorecard.md), [interview and permission requirements](../productivity82/fieldwork.md) and their original denominators intact. Do not pool cohorts.

## Freeze before practice

Use the four [independent panels](../../../yawn/evaluation/workbook82/controls.json) locked at d42e4f9, the [original participant template](../../../yawn/evaluation/workbook81/README.md), and [allocation and invoice controls](../../../yawn/evaluation/study116/design.py). Neither application output nor spreadsheet output sets an answer. A historical AWS invoice probe uses the unchanged April 2025 CUR from invoice94 and four summary variants with matching account, issuer, invoice ID and dates. Usage is 30 × USD 8,000, tax is 8% of pretax. The signed pretax differences are +2,400, −2,400, +4,800 and −4,800 for A–D. The invoice probe is separate from the rolling compute budget. Use raw source tools in either arm. The supplied template has no invoice tab. Do not present an independent column sum as a workbook feature.

Take eight eligible independent controller slots in screening order, without replacements. No one is enrolled. Keep exact order from design.py for both visits. Each method gets each form twice, once in each position. Separate prior files, saved notes and fresh working copies. Operators know which tool they use. A custodian codes submissions randomly and removes branding, steps and timestamps before a separate scorer receives the form, submitted figures, cited source rows and rubric. Keep method, participant lookup and elapsed times concealed until correctness locks. Reconcile disputes with a second authorised scorer or leave unknown.

## Two clocks

First contact takes 25 minutes including briefing and changeover. Each method has two minutes of setup and eight minutes to complete the second close. Reopen the third close 3–7 days later, same order, eight minutes each. No advance notification of the financial pattern. Keep the exception module separate and optional. Report all actual gaps, prior fluency, accommodations and order effects. Neither first-use onboarding on prepared history nor a scheduled return measures adoption. Measure initial provisioning, maintenance, export and warm-up by role in addition to the operator time. If a method starts with extra information, stop the pair.

For each task preserve time to first submission, even if wrong. Time passive tool waits separately. Reading, file preparation, mapping, repairs, manual calculations, checking, writing and handoff count as active. Never pause for difficult work. Exclude only administration and breaks. Stop at the elapsed cap including waits. Preserve timeouts, assistance, outages, corrections and confusions. Log assisted recovery separately after locking both methods. Never count overlapping operator work twice. Keep unknowns blank. Capture timing on approved paper after permission. Use no live observation software.

## Decide before looking

Primary descriptive measure is repeat active seconds S minus Y within a controller with two unaided correct repeats and comparable prior state. Show each difference and percentage of S, medians separately, first-position split, failures and omissions in all eight slots. Positive means less time in Y. Show S and Y setup, first review, passive waits, external work, checker effort and independent full-chain success separately. Require exact USD amounts and dates, traceable support and bounded conclusions. An error, unsupported conclusion, substantive help, missing requirement, disputed grade, late submission or unresolved interruption cannot yield a speed win. Never impute a zero or suppress a loss.

The short exercise tests feasibility. Advance to considering the longer study only if all eight assigned slots are accounted for, at least seven have two correct repeats, Y has no lower completion in either period and no additional financial error or unsupported claim in any pair. Any critical trust failure pauses the round. Otherwise repair or simplify the failing step and repeat on a fresh panel. Show adverse results even after repair. The eight-minute task cannot demonstrate the long protocol's twenty-minute saving. No pricing, pilot, recruitment or demand decision follows.

## Custody

Only fictional rehearsal is authorised. Never distribute the source tree, complete kit, facilitator view, key or future files to an operator. The facilitator controls release on a different device and gives only the individual extracted stage on a clean device. Keep the test arm off the repository and shared filesystem. Stop on a leak, unmatched date or unexpected real data. Before any human use require founder and custodian approval, reviewed notice, separate permissions for participation, observation and independent review, an approved retention window, withdrawal drill, accessible materials and a checked spreadsheet client. Keep any future records separate from this exercise and its code.

## Run from `yawn/`

Use Python with the project's pinned enterprise dependencies, Playwright Chromium with axe-core, and the same optional bundled spreadsheet runtime as [workbook81](../../../yawn/evaluation/workbook81/README.md). This rebuilds the original template, verifies the independent panels, runs the saved-workbook recalculation and checks the application’s parsers without starting a database or server. Use only a fresh destination. The date is the UTC cutoff for the optional budget module.

```sh
export PATH="$PWD/.venv/bin:$PATH"
out=$(mktemp -d)
bash evaluation/study116/run.sh "$out/study" "$(date -u +%F)"
node evaluation/study116/check.cjs "$out/study" "$out"
(cd "$out/study" && shasum -a 256 -c checksums.txt)
printf '%s\n' "$out/study/index.html"
```

Open the printed path offline. The index, checksum list, four answer pages, prior-only participant workbook and 36 ZIPs remain with the facilitator. Open the score sheet to print two A4 pages. All instructions run without scripts. No form collects personal details. The ZIPs are separated by stage, with no shared navigation, answer files or external dependencies. Separation requires a facilitator with a different device. It does not secure a shared directory. Checksums signal file changes and do not certify authorship.

The builder uses a disposable, trusted source directory under control of the script. Do not substitute untrusted packets. Run the [matched preparation](../../../yawn/research/README.md#round-82--use-a-different-form-with-each-method) only on an isolated, disposable local study workspace. It provides exactly the previous Aster and Cedar closes. Preserve the same decision note in each arm. The preloaded workspace removes credential creation and the first historical import from the timed task. The controller still locates and validates the initial close. Do not generalise this to setup from scratch. Require equivalent preparation time accounting before any later human session. Do not use a role switcher to enforce access. If isolated reviewer credentials are unavailable, give only a read-only exported brief and matching source copies to both checkers.

For a no-dependency source check, run `python3 -m unittest evaluation.test_study116`. This exercises matching, control provenance, counterbalancing, the signed invoice arithmetic, release isolation and refusal to overwrite an existing destination. A complete replay requires the optional runtime. The earlier four-arm founder desk can train observers on timing conventions, but its times, thresholds and schedule cannot be used for this short exercise.

## Interpretation of the synthetic rehearsal

| Unit and denominator | Maintained spreadsheet | Application functions |
| --- | --- | --- |
| Aster, 8 changes across 4 forms | All provider movements and matched weekday subtotals agreed to cents. | All provider movements agreed to cents. The four first comparisons identified the peak source pair. The first pass left the subtotal to the operator. The revised evidence view and brief include all seven weekday subtotals for the matched provider when both checked periods are adjacent four-week cycles with one provider entry per day. |
| Cedar, 20 file states across 4 forms | Prior close, stale coverage, two accepted versions and a duplicate hold in each form. All 16 shared estimates agreed to cents. | Same states and estimates. This replay checked the calculation boundary, without approval or reviewer UI. |
| Separate AWS account, 4 disputes | Independent raw sums check all four controls. There is no invoice tab. Time a competent query or manual calculation separately. | Four exact signed pretax differences. The summary cannot assign a discrepancy to a particular usage day. |
| Verification, warnings and time | File evidence and earlier versions can support review. No independent checker, client-specific rendering measurement or timed task. | Parser checks cannot measure notification delivery, repeat notices, help, usability, operator time or correct handoff. |

The result covers all four forms without skipped cases. These are related variants of the same template, two directions of correction and the same 30-day invoice usage file. They are not independent organisations. The measurements are deterministic agreement checks, without statistical precision beyond those records. Neither native desktop Excel nor a participant was involved. No speed, savings, adoption or general coverage estimate is justified. The workbook initially had a direct subtotal advantage. Both methods now offer that arithmetic and the same optional row-check instruction. All eight matched subtotals reproduced the frozen answers. The app does not rank combinations across every provider. Human effort remains unmeasured.

Classify a missed warning when an eligible fresh projection above budget goes unreported. A false alarm includes calling the recorded threshold reached below 90% or issuing a current forecast from the delayed export. A repeated notice is another escalation for the same unchanged condition without new evidence. A revised estimate is a separate event. Issuance logs and a repeated delivery would be needed for a system-level rate. Keep those counts unknown in this rehearsal. Distinguish gate failures, assistance and recovery in the first-attempt record.
