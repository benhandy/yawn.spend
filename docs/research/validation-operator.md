# Controlled validation · operator playbook

Run the commands in this guide from `yawn/`.

## Scope and eligibility

Current approval covers internal fictional exercises only. A future controlled trial needs separate authorization, participant agreement, reviewed data handling and an isolated customer-operated environment. Never put private files into this demo. Do not invite participants from this checkout.

Qualify a business with one budget owner, a finance reviewer, a defined account and currency or credit pool, an approved limit, two complete billing cycles, an observable daily source and an action someone can take. Confirm the native alert policy and baseline intervention time. Exclude blended scopes, inferred prices, unreconciled credits, unrepresentable precision, missing dates, disputed ownership, absent permission or sources later than the decision window. If native alerts meet the need, stop.

Before an approved session, write down the account boundary, timezone, pricing basis, rollover, acceptable delay, materiality, intervention lead, maximum review minutes, correction window, retention dates, exit owner and stop conditions. Keep external delivery off. Confirm a delegated operator can restore a disposable copy. No standing support access.

## Local rehearsal

Run `python3 ../demo.py` from a fresh trusted checkout. The launcher manages PostgreSQL. Use the [participant guide](validation-guide.md) in Cedar, the simulated warning in Aster, and a separate daily CSV in Birch. Existing installs are never repopulated. To reproduce the unattended test on a disposable, unused Birch budget with development browser dependencies installed, run `node enterprise/source_check.cjs http://127.0.0.1:PORT/demo/ "$PWD"` with the printed port. This opens a one-minute schedule, closes its browser context and waits for the worker. [Publishing rules](../budget/budget-monitor.md#schedule-a-local-file) and [provider matrix](../budget/providers.md) apply. The source owner must remove the original export separately. No provider credentials belong in files.

| Stage | Owner | Reviewer | Operator |
|---|---|---|---|
| Before cycle one | Confirm terms, actual threshold and decision window | Independently total daily records | Verify permissions, worker, last successful read and recovery |
| Weekly | Check Watch as well as Review now. Assign a question and deadline | Verify evidence freshness, scope and correction basis | Measure missing days and source interruptions |
| First close | Reconcile remaining budget and all credits | Check the statement separately and sign off exceptions | Keep the source connected through the agreed correction window |
| Second cycle | Repeat unassisted, log response and changes | Compare the initial estimate, observed close and later corrections | Record lost opportunities and intervention lead |
| Exit | Decide whether to continue | Record unresolved exceptions | Revoke access, disconnect, delete, verify and document residuals |

A saved invoice and a budget feed are separate evidence. Verify identical account, unit, period, contract basis and overlap before manual reconciliation. List exclusions. A hold requires replacement evidence, never a balancing row. Do not archive a disputed cycle. If the statement arrives after archive, retain the discrepancy separately and escalate. No automatic reopening.

## Repeatable records

**Weekly review** — account and dates / cutoff / check time / gaps / recorded and remaining / earliest projected crossing / days needed / owner / question / action and next review / review minutes.

**Warning investigation** — first observed fact / first visible forecast / first call to act / native alert time or unknown / suspected cause and supporting record / acknowledged by role / planned or reported action / later outcome / confidence and unresolved questions. Do not infer causation.

**Monthly finance review** — approved amount / reporting basis / initial projection and date / corrected total / statement total / differences with row references / missed or late risks / false interruptions / interventions reported / next-cycle decision. Preserve every revision and label modeled estimates.

**Interview** — When did you first understand the position? Which date did you trust? What did the warning change? Which earlier warning did you dismiss? How do you know it was unnecessary? What would you have done using native tools alone? What slowed the review? Would you return next month? Who would approve a paid test, for what outcome and under which conditions?

**Unsent invitation draft** — Would you try a supervised fictional exercise across two budget cycles? We’ll check whether daily records arrive early enough to make a decision and how much investigation each warning requires. A separate two-bill exercise explains provider changes. Please bring no private records or credentials.

## Measurement and decisions

Use one local file per authorized exercise outside the checkout. No automatic telemetry. The worksheet accepts four columns `source,cycle,metric,value`. Run `python3 -m evaluation.trial_log PATH`. Keep the header only until observations exist. Do not paste names or notes.

- Source is synthetic for automated rehearsals, observed for measured participant tasks and self_report only for direct answers. Cycle is 1 or 2.
- Record seconds to onboarding, acceptance, first_result and first_warning from entry. Time investigation, acknowledgement, resolution and correction from the corresponding task start. Use lead for seconds from warning to first crossing. Record missing or late opportunities separately, never silently impute success.
- Enter 1 or 0 per opportunity for first_attempt, unassisted, return, cycle_complete, reconciled, false_alarm and repeat_investigation. Count false alarms only after reconciling the close. Count repeat work on unchanged risk separately. Compare review minutes with the native process. Preserve unknowns and explain missing denominators outside the file.
- Only direct yes/no answers populate understood, useful, confident, continue and consider_payment. Do not score abstentions. A positive answer is not a purchase.

Proposed supervised pilot gate, to agree before enrolment: both closes reconciled, zero unexplained differences or known breaches missed, evidence available by the agreed cutoff on at least 95% of closed days, at least 90% of actionable material events surfaced with the agreed intervention lead, no more than one unnecessary actionable interruption and 30 minutes of avoidable review per account per cycle. No material events means insufficient evidence. Stop for any data boundary failure. Small samples warrant further validation even if gates pass.

Before payment require named operational and financial owners, acceptable measured workload and lead relative to native controls, an independently reviewed support and incident plan, authorized environment and recipients, and explicit buyer agreement. Before hosting verify identity, isolation, secret storage, recovery objectives and retention controls on the intended platform. No certifications are implied.

## Exit and residuals

Revoke reviewers and sessions, disconnect and remove the producer copy. Delete billing data in the workspace, verify empty history after restarting, check pending work and stale links, and remove downloaded reviews, worksheets and screenshots according to the agreed schedule. Local nonfinancial audit and deletion records may remain. Backups require retention expiry and deletion replay, never promise immediate erasure from all copies. Restore accepted evidence into an isolated target. Reconcile before access and require a new source connection. Follow [demo cleanup](../demo.md) for disposable state only.
