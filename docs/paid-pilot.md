# Two bills, one decision

**Current decision — rehearsal only.** Use fictional files and local accounts. No customer has been enrolled through this exercise. Participant outcomes, paid demand and willingness to renew remain unmeasured. Keep the [private beta restrictions](private-beta.md) in force. No outreach, real files, offer, payment or hosting is authorized.

The proposed pilot helps a finance owner answer one recurring question. Which provider changed the bill, what supports that finding and what should IT check before the next spend decision?

## Rehearse now

Use the [five-business fixture guide](../evaluation/cycles/README.md) in a disposable [local workspace setup](business.md). Give each business its own owner and read-only reviewer. Start each first cycle empty. For cycle two, submit the designated hold file first, if present. Follow the assigned recovery path. Keep the clean Opal file out of the owner’s hands and preserve the failed attempt. Use the [answer key](../evaluation/cycles/panel.json) only for scoring. Confirm that deleting one workspace’s bills leaves the others intact.

## Before offering a pilot

Use this as an internal decision sheet. Each row needs an accountable person, dated evidence and approval before the relevant activity. Blank terms remain open.

| Decision | Evidence to obtain |
|---|---|
| Who may participate | Project owner approves outreach separately. Aim for 3–5 businesses with recurring comparable exports, a finance owner, IT counterpart, independent reviewer and a buyer who can decide whether to continue. |
| Where data may go | Complete the [control review](control-review.md). Approve hosting, managed identity, region, subprocessors, support access, recovery objectives, incident contacts and response procedures. Explicitly authorize each business before intake. |
| What may be observed | Agree on purpose, fields, de-identification, file access, custody of the answer key, session observations, withdrawal and deletion deadlines. Obtain documented permission for the activity. Default to no recordings, screenshots or raw files in research notes. |
| What the buyer receives | Two billing reviews covering the same business scope, a source check, a revision-specific brief and a follow-up decision. Agree on supported inputs, exclusions, delivery dates, support hours, response targets and escalation. |
| What the buyer pays | Approve price, currency, tax treatment, invoice timing, payment terms, duration, cancellation, refunds, renewal and the exact paid continuation offer. Record a version and decision deadline. Do not assume renewal. |
| How the buyer exits | Agree on portable export, revocation, account closure, active data deletion, backup expiry, retained audit fields and evidence of completion. A downloaded brief omits aliases and cannot replace the source export. |

## Run the two cycles

**Prepare separately.** Assign a pseudonymous business code. Before seeing product output, an independent scorer and the authorized reviewer agree on the source totals, printed controls, provider movements, expected holds and supporting row numbers. Seal a versioned key away from the observer and operator. Use the [comparison contract](recurring.md). Require completed, nonoverlapping windows of equal length, one currency and consistent accounts, filters, units and aliases. A repairable transcription error can occur in an eligible pair. Record ineligible scope or period differences explicitly. Never trim an unequal month or add missing zeroes to pass.

**First bill.** Ask, “Can you prepare this bill for a colleague to check?” Observe silently. Record the first outcome before offering help. Ask the owner to identify the total, evidence status and one question for IT. The reviewer independently traces a charge. Save the accepted baseline, note its revision and sign out. A single bill cannot explain a change.

**Return bill.** In a future approved study, wait for the next actual bill. In a rehearsal, sign back in with the second fictional export and label the interval simulated. Ask, “What changed, where can you check it and what would you investigate?” Start timing on first file selection. Preserve elapsed time through holds and retries. The reviewer checks dates, exact amounts, provider direction, offsets, control status and source rows in both periods against the sealed key. Record disagreement before resolving it. Stop timing only at the first correct, confirmed explanation. An automated match is a test result. Human confirmation requires a separate reviewer decision.

**Hand off the decision.** Identify the next check, its owner, the evidence needed and a review date. Ask IT what would distinguish usage from a rate change. Reopen the corresponding brief as the reviewer. Recheck any corrected revision before sharing. A spending decrease alone proves neither savings nor causation.

**Classify intervention.** Keep the first attempt and final outcome. Record each intervention and its elapsed time. Report the highest level used.

| Level | Example | Scoring |
|---|---|---|
| Self | Owner follows the product’s guidance and corrects the source | Unassisted |
| Assisted | Observer explains a field or asks the owner to check a control after the first attempt | Assisted, eligible for nonengineering success |
| Engineering | Staff repairs a file, changes code, edits stored data or manually bypasses the normal path | Engineering rescue, excluded from the success numerator |
| Unresolved | Correctable hold remains at close | Failed outcome, retain actual assistance level |

Never coach the answer or override a hold. Record timeouts, abandoned attempts and incorrect explanations independently of completion times.

## Score once per business and planned pair

Freeze the cohort, observation window, second-bill due dates and scoring criteria before the run. Separate synthetic results from participant results throughout. Report counts before percentages. With no observations, report **unmeasured**. Do not pool simulation and human times.

| Measure | Numerator and denominator or timing rule | Proposed threshold |
|---|---|---|
| Correct explanation | Median elapsed time among correctly confirmed pairs. Show sample size, unassisted and assisted times separately, plus all missing or failed confirmations. For an even sample average the two central times. | At most 10 minutes |
| Comparable pair success | Correct reviews without engineering intervention / all independently eligible pairs, including held or abandoned eligible pairs. Also show self-only successes and all exclusion reasons. | At least 80% |
| Recovery | Corrected and accepted uploads / distinct correctable hold episodes. Retries for the same unresolved issue are one episode. Show self, assisted, engineering and unresolved counts. | Investigate each failure before setting a target |
| Repeat use | Businesses that return with a second actual bill / all enrolled businesses whose second bill was due. Show not-yet-due cases separately. Include returns with a hold. | At least 3 businesses return |
| Paid continuation | Businesses explicitly accepting approved paid continuation terms / businesses receiving that offer. Show all enrolled, eligible, offered, pending, declined, unreachable and never-offered counts. | At least 2 businesses accept |
| Trust | Count confirmed exposures and unsupported verified claims across every attempt, including holds and excluded pairs. | Zero. Stop the affected workflow on any event. |

**Example of denominator discipline.** Three correct reviews and one unresolved eligible hold give 3/4, or 75%. An additional ineligible pair stays visible but does not change that fraction. A scripted second upload cannot count as a customer return. An expression of interest cannot count as paid acceptance.

## Record the closeout

For authorized use only, keep a minimal record in approved storage outside Git. Use one row per business and link additional hold observations by code. Do not include credentials, customer names, provider labels, file contents or links granting access.

```text
Business code | due date | actual return date | eligible / reason | key version
Cycle | revision IDs | first outcome | hold code | assistance / elapsed | final outcome
Reviewer role | evidence coordinates | confirmed / disputed | elapsed | next check / owner / date
Offer version | presented / decision dates | decision | departure reason | follow-up permission
Access revoked | export delivered | deletion receipt | remaining retention / deadline | closure owner
```

Ask the buyer, “Which decision changed, what still took manual work and would you continue on the proposed terms?” Separate a decline from no response. Record the buyer’s reason in an approved category such as limited value, format mismatch, trust, effort, price, procurement delay or unknown. Respect withdrawal immediately. Execute the agreed exit process and verify completion. Never count silence as retention.

If a trust check fails, follow the [incident runbook](private-beta.md) before further analysis. Otherwise review failures and departures first. Favor improving the decision and handoff over adding integrations. Even a successful future cohort requires a separate expansion decision.
