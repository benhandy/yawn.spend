# A supervised review in 18 minutes

Start with the [investment decision](decision.md) and [eligibility criteria](market.md).
Use fictional data only. Keep every existing provider safeguard active. This is a
rehearsal. No outreach, participant recording, live billing, hosting or delivery
is enabled by these instructions.

## From a clean checkout

Use Python 3.13 from `yawn/`. Build once on the facilitator's computer.

    python3 -m public.discovery
    python3 -m public.portable

Open `reports/discovery.html` for the warning timeline and calculator.
Open `reports/yawn-spend.html` for the wider interactive review. Either file
works independently in a modern browser with JavaScript, including offline.
Reset restores the defaults. Neither file needs billing data or an account.
Run `python3 ../demo.py --tour` for the local public site, or `python3 ../demo.py`
in a separate terminal for the disposable team workspace. First team setup
needs access to the pinned packages. Follow the repository setup guide for
supported systems. Stop each local server with Ctrl+C.

1. **Minutes 0–3.** Establish the decision owner, current provider controls and required time using the [interview](interview.md). Keep problem discovery separate from a guided usability session.
2. **Minutes 3–11.** Use the [script](demo.md). Compare growth with a brief spike, earlier native evidence, the spreadsheet and an ideal cap. Check labour and disruption costs.
3. **Minutes 11–16.** Open Aster as owner. Start the simulated feed or reopen Budget. This separate rolling exercise starts with the same fourteen amounts. Review terms, evidence cutoff and the earliest projected crossing. In budget settings allow time for local holidays and partial days. Keep the 3-day default for the baseline. Record an investigation and planned action. Return as reviewer. Use Cedar on a clean install for two-cycle practice.
4. **Minutes 16–18.** Ask what the owner would do differently, when and why. Compare with the [provider matrix](providers.md). Use the [scorecard](scorecard.md) only after research approval. Review [trust boundaries](trust.md) and [partner exit conditions](partners.md).

## Verification

Run `python3 -m unittest public.test_discovery` and after building the file,
`node public/discovery-check.cjs reports/discovery.html` with the browser
dependencies pinned in the offline workflow. Use the [sealed study](../../../yawn/evaluation/discovery79/README.md)
for the independent panel and [policy notes](../../budget/watch-priority.md) for escalation.
The interactive example uses midnight after each complete day as the early reference.
The study gives privileged references an occurrence-time advantage. Neither observes
a real provider. A threshold is a reason to review, even when no overrun follows.
The study counts that work as burden for the overrun objective.
