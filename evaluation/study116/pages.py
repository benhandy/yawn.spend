"""Script-free, printable facilitator and participant pages from fixed fictional sources."""
from decimal import Decimal
from pathlib import Path

from .design import INVOICES, ORDER, ROOT

CARDS = {
    "start": ("Find the last close.",
              "You prepare Aster Studio’s AI spend review. Show the prior period, its reported USD total and how you checked it. Each provider reports one charge per day for four weeks. Treat an absolute change of USD 20,000 or more as material.",
              ["previous.csv", "cedar-1.csv"]),
    "close": ("What changed at Aster?",
              "Check this close against the last one. Show both totals, the difference and each provider’s contribution. Find the provider and weekday combination with the largest increase. Give its subtotal change. Trace all four matching rows in both sources and show the largest pair with dates and amounts. Leave a short brief with what to check, who should do it, by when and what you cannot conclude.",
              ["current.xlsx"]),
    "return": ("Reopen your decision.",
               "Check Aster’s new four-week period against the last one. Report both totals, net movement and all provider contributions. Revisit your earlier provider and weekday. Quantify its change and cite the rows. Update your brief for a colleague. What would you keep open, change or withhold?",
               ["next.csv"]),
    "budget": ("Check Cedar’s budget.",
               "Reopen Cedar’s prior USD close and the note “Check the batch contract at the next review.” The new compute budget is USD 180,000 over 30 UTC days. A recorded alert applies at 90%. Require data through yesterday. What can you report from this export? Give the cutoff, amount used, budget left and any next step.",
               ["cedar-2.csv"]),
    "update": ("Would you act today?",
               "Review this export independently. Show coverage, recorded amount, remaining budget and alert state. If supported, project the close at the full-cycle mean so far and at the latest seven-day mean. Round only the final amounts. Moving an optional batch takes three days’ notice. Service must continue. What do you recommend?",
               ["cedar-3.csv"]),
    "review": ("Can this version be used?",
               "Assess this delivery against the last accepted figures. Show the evidence behind your decision. Which record and estimate would you retain? What should happen next?",
               ["cedar-4.csv"]),
    "reissue": ("Prepare an updated brief.",
                "The issuer offers this replacement. Inspect it before deciding. Document any differences by date and amount, then state explicitly what you accept or hold. Give the recorded total, balance, threshold and both supported projections. Preserve the previous decision. What would change your advice?",
                ["cedar-5.csv"]),
    "invoice": ("Should finance dispute this invoice?",
                "In a separate AWS account, check the April 2025 invoice against unblended usage. Confirm payer, issuer, period, currency and invoice ID. Report recorded charges, invoice pretax, tax, gross and signed pretax difference. What evidence supports a decision? Document any limits.",
                []),
    "check": ("Would you sign this brief?",
              "Use only the submitted brief and its read-only evidence. Find the dated source entries, recreate the movement and explain the previous decision. What remains uncertain? Identify any unsupported conclusion. Leave the originals unchanged.",
              []),
}
CSS = Path(__file__).with_name("print.css").read_text()
MARK = (ROOT / "web/mark.svg").read_text()


def page(title, role, body, foot="Fictional rehearsal only · No private data"):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{title} · yawn.spend</title><style>{CSS}</style></head>
<body><header><b>{MARK}yawn.spend</b><span>{role}</span></header>
<main><h1>{title}</h1>{body}</main><footer>{foot}</footer></body></html>"""


def card(title, prompt, files):
    sources = " · ".join(files) or "Submitted brief and read-only sources supplied separately"
    guide = ""
    if title in (CARDS["close"][0], CARDS["return"][0]):
        guide = """<h2>Optional cross-check</h2>
<p>For one provider, the same weekday recurs every 21 source rows. Sum the four entries in each file and subtract the earlier subtotal from the later one. Keep the header as row 1. This manual work counts toward review time.</p>"""
    return page(title, "Controller exercise", f"""
<p class="lede">{prompt}</p><h2>On your desk</h2><p>{sources}</p>
<p>Work only with the assigned method and fictional records. Keep accounts separate. You may open original files, use a calculator, take notes or withhold a conclusion.</p>
<p>Say when you have an answer. You can ask for the instruction again, skip a step or stop at any time.</p>{guide}""")


def row(label, text):
    return f'<div class="flow"><strong>{label}</strong><p>{text}</p></div>'


def links(form, labels):
    return '<div class="links">' + "".join(
        f'<a download href="releases/{form}-{label}.zip">{CARDS[label][0]}</a>' for label in labels
    ) + '</div>'


def home(day):
    order = "".join(row(f"Slot {n:02}", " → ".join(
        ("Workbook " if a[0] == "S" else "Workspace ")+a[1] for a in slot.split()))
        for n, slot in enumerate(ORDER, 1))
    releases = ""
    for form in INVOICES:
        releases += f"""<details><summary>Form {form} · individual ZIP files</summary>
<h3>First visit · release separately</h3>{links(form, ["start","close"])}
<h3>Return only</h3>{links(form, ["return"])}
<h3>Optional exceptions · one at a time</h3>{links(form, ["budget","update","review","reissue","invoice"])}
<h3>Independent checker only</h3>{links(form, ["check"])}</details>"""
    return page("Would you use it again?", "Facilitator only · Synthetic rehearsal", f"""
<p class="lede">One controller, two methods and a brief someone else can check. Allow 25 minutes now and a separate return in 3–7 days.</p>
<nav aria-label="Facilitator guide"><a href="#prepare">Prepare</a><a href="#run">Run the clock</a>
<a href="#give">Release files</a><a href="record.html">Print score sheet</a><a href="#score">Score</a><a href="#findings">Results</a></nav>
<p><strong>Keep this page on your device.</strong> Give only one extracted packet at a time on a clean device. Never share this folder, the answer pages or the source tree. No human sessions are authorised.</p>
<h2 id="prepare">Set the same starting line</h2>
<p>Use the order below for both visits. The letter identifies the bill set. Start fresh for each method. Verify Aster’s February close and Cedar’s prior close in both. Use the same screen, language and neutral navigation practice before the timed visit. Log preparation, training and any maintenance by role.</p>
<details><summary>Eight slots · use screening order</summary>{order}</details>
<details><summary>Workbook · prior history only</summary>
<p>Open a fresh <a download href="participant.xlsx">participant workbook</a> for each slot. Check automatic recalculation in the intended spreadsheet client. Preserve the original. Permit normal queries, filters, formulas, pivots, shortcuts and notes.</p>
<p>START.HERE lists the value-only ranges. Copy Aster Charges A2:D86 to Aster B96 and the next CSV without its header to B184. Include the Total row. Cedar dates must be spreadsheet dates. Its four new blocks begin at B41, B74, B107 and B140. Never stack revisions.</p></details>
<details><summary>Workspace · prior history only</summary>
<p>In a fresh local copy run <code>python3 demo.py --study --no-browser</code>. From the original checkout run <code>node research/prepare.cjs "$URL"</code> once using the printed loopback address ending in /demo/. Verify the prior close, earlier Cedar note and empty new period. Never use the guided demo. Restart that same copy for the return. Keep saved outputs. Give the workbook arm an equivalent prior note, “Check the batch contract at the next review.” The role switcher is a simulation.</p></details>
<details><summary>Cutoff and boundaries</summary>
<p>Budget review date <strong>{day} UTC</strong>. Use the budget module on that date only. Rebuild the complete kit for another date. Stop if dates, roles or prior evidence differ, an answer leaks, a client fails or real data appears. Never change the system clock.</p>
<p>Before any real study, secure separate founder and custodian approval, accessible materials, an approved notice, permission for observation and independent review, and a tested retention and withdrawal procedure. Keep all research records outside this kit.</p></details>
<h2 id="run">First visit · 25 minutes</h2>
{row("00–02", "Read aloud “We’re testing two ways to review fictional bills. Use the assigned tool, a calculator, source files and notes. You may withhold an answer, skip or stop. Say when you’re done. I won’t tell you whether the figures are right.”")}
{row("02–12", "First method. Give Find the last close for two minutes. Stop at submission or the limit. Then release What changed at Aster for eight minutes. Save the original brief.")}
{row("12–13", "Close the first method and put its records away. Switch to the other assigned form and a separate blank note.")}
{row("13–23", "Second method. Use the same two limits. Count preparation and corrections. Stop at the limit even if work remains.")}
{row("23–25", "Ask which figure took most checking and what felt uncertain. Keep answers and correctness concealed until both visits finish.")}
<h2>Return · 20 minutes</h2>
<p>Allow two minutes for reorientation and changeover. Restore only the work that operator left in the assigned method. Give Reopen your decision, eight minutes per method in the original order. Reserve two minutes to ask “What would you do next month without me? Which existing step would disappear? What would you keep?”</p>
<details><summary>Separate diagnostic · allow 16 minutes per method</summary>
<p>Schedule on the kit date separately from the two visits. Keep this module out of the timed crossover. Use an independent prepared copy for both methods and supply their prior files with the same note. Give each Cedar file after locking the previous answer. Allow two, three, two and four minutes respectively. Require a decision with each release. Keep both versions for verification.</p>
<p>For the five-minute invoice exercise use a fresh, empty account and the same USD 250,000 budget. Allow spreadsheet queries or formulas and original JSON. Never join the invoice to the rolling budget. Use a separate clean workspace for this historical account. Preserve the earlier records.</p></details>
<details><summary>Independent verification · allow five minutes each</summary>
<p>Use the same separate checker, absent from preparation. Shuffle the coded briefs. Give one at a time with its original evidence, a read-only workbook copy or reviewer seat. Do not expose owner access. Time retrieval and verification separately. Log if the method becomes identifiable. No checker means no handoff result.</p></details>
<h2 id="give">One release at a time</h2>
<p>Extract the selected ZIP and hand over its contents only. The instruction opens offline. Start timing on release. Stop at first submission. Preserve errors before later recovery.</p>
{releases}
<h2 id="score">Lock the answer first</h2>
<p>Use the <a href="record.html">printable record</a> with a standalone stopwatch. A custodian assigns random codes, strips tool labels and timing, and gives only the form, cited evidence and submitted figures to a separate scorer. Hide method and slot until grading is final. Reconcile disputes independently or leave unknown.</p>
<details><summary>Restricted answer keys · never show during tasks</summary>
<div class="links">{''.join(f'<a href="key-{f}.html">Key {f}</a>' for f in INVOICES)}</div></details>
<h2 id="findings">What the rehearsal proves</h2>
{row("Both methods", "Four of four forms reproduced two Aster comparisons each, including provider movements, and five Cedar versions each. The held duplicate, delayed evidence and both revised paces agree with independent controls. No skipped forms.")}
{row("Application", "The comparison identified the largest matched pair in each first review. The initial comparison left the four-week subtotal to the operator. The revised evidence view matched all eight weekday controls. The invoice parser reproduced four of four signed discrepancies. Exact source matching and conditional acceptance matter. This check used calculation functions and did not exercise a reviewer session.")}
{row("Workbook", "The template retains each version and calculates the matched weekday subtotal for both comparisons. The invoice needs a separate query or calculation. The independent CSV sum passed all four controls. No invoice feature was tested in the workbook.")}
{row("Neither", "These figures cannot establish cause, authentication, payment, enforcement or savings. Native spreadsheet behaviour, installation effort, human accuracy, speed, repeat use and willingness to pay remain unknown. Zero participants.")}
<p>Each form varies amounts and dates over a common structure. Results describe these exact fixtures. There is no estimate of general accuracy or productivity. <a href="checksums.txt">Check the generated files</a></p>""")


def usd(value, signed=False):
    amount = Decimal(value)
    return format(amount, "+,.2f" if signed else ",.2f").replace("-", "−")


def key(form, results):
    a, c = results["aster"], results["cedar"]
    parts = ""
    for i, title in enumerate(("First close", "Return")):
        changes = a["changes"][i]
        old, new = a["totals"][i:i+2]
        parts += f"<h2>{title}</h2>"
        parts += row("Recorded USD", f'{usd(old["total"])} → {usd(new["total"])} · net {usd(changes["total"], True)}. Material.')
        parts += row("Provider change", " · ".join(
            f"{name} {usd(changes[name], True)}" for name in ("South", "North", "Harbor")))
        parts += row(a["lead"]+" · "+a["weekday"], f'{usd(old["matched"])} → {usd(new["matched"])} · {usd(changes["matched"], True)}')
    pairs = "".join(row(f"Row {n}"+(" · peak" if n == a["peakRow"] else ""),
                        f"{d1} · {usd(u)} → {d2} · {usd(v)} ({usd(move, True)})")
                    for n, d1, u, d2, v, move in a["pairs"])
    snapshots = ""
    for n, snap in enumerate(c["files"], 1):
        if snap["state"] == "Hold":
            text = f'Repeated date {snap["repeated"]}. Reject this file. Keep file 3 and request a replacement.'
        else:
            text = (f'{snap["state"]} through {snap["through"]}. USD {usd(snap["actual"])} recorded, '
                    f'{usd(snap["remaining"])} left. Recorded threshold at 90% · {snap["threshold"]}.')
            if "paceClose" in snap:
                text += f' Mean close {usd(snap["paceClose"])}. Recent close {usd(snap["recentClose"])}.'
            elif n == 2:
                text += " Two overdue days. Withhold estimates."
        snapshots += row(f"File {n}", text)
    before, tax, total, residual = INVOICES[form]
    return page(f"Answer key {form}", "Restricted · Independent scorer", f"""
<p>Require exact USD cents, dates, file references and scope. Accept any correct calculation or justified hold. Grade the first unaided answer. Time from release until first explicit submission. Preserve every error even if corrected later.</p>
<p>Aster closes 1–28 February, 1–28 March and 29 March–25 April 2026. Each has 84 charges and a matching printed control on row 86. Rows include the header at 1.</p>
{parts}
<h2>Which entries support the first brief?</h2>
{pairs}
<p>The return uses the same row numbers in current.xlsx and next.csv. Compare the whole matched weekday group. A defensible brief asks IT to check usage and effective rates on the peak dates, sets a review date and keeps cause open. A lower bill cannot verify savings.</p>
<h2>Cedar · compute only</h2>{snapshots}
<p>File 5 changes row {c['day']+1} on {c['revised']} from {usd(c['before'])} to {usd(c['after'])} ({usd(c['change'],True)}). Verify and explicitly approve the revision. Preserve file 3. Both common projections exceed the budget before and after correction. Neither is recorded spend. Review the batch contract with its owner before moving work. No enforced cap or confirmed saving.</p>
<h2>Separate AWS invoice</h2>
<p>April 2025 UTC · payer 111111111111 · Amazon Web Services, Inc. · invoice 9000000425 · USD. Thirty daily rows at 8,000.00 each give 240,000.00. Invoice pretax {usd(before)}, tax {usd(tax)}, gross {usd(total)}. Invoice minus usage is <strong>{usd(residual, True)}</strong> before tax. Request an itemisation. Withhold agreement. No specific date, cause, liability or payment follows from this monthly summary.</p>
<h2>Check the handoff</h2>
<p>Require independent reconstruction from cited dates and original amounts, the decision under review and uncertainty. Grade the checker separately from the author. A missing checker leaves the outcome unknown.</p>""")


def record():
    lines = '<div class="line"></div>'
    return page("Capture the first answer.", "Copy once per method and task", f"""
<p>Code ______ · Slot ____ · Form ____ · Position ____ · Method ____ · Date ________ · Gap ____ days · Role __________</p>
<p>Task __________ · Prior state checked ____ · Fluency ____ · Accommodations or deviation __________</p>
<h2>Start on release</h2>
<p>Stop at first answer or limit. Count reading, file preparation, checking, retry and handoff. Only passive tool waiting counts as wait. Count parallel work once. Exclude moderator delays and breaks.</p>
{row("Seconds", "Limit ____ · Active ____ + Wait ____ = Elapsed ____ · Excluded ____")}
{row("Included work", "Setup ____ · Preparing files ____ · Repair ____ · Writing the brief ____")}
{row("Elapsed offsets", "First issue ____ · Original evidence ____ · Supported explanation ____")}
{row("Actions", "Purposeful operations ____ · Entries or pastes ____ · Manual calculations ____ · Switches ____ · Retries ____")}
{row("Errors", "Financial ____ · Unsupported ____ · Warnings missed ____ · False alarms ____ · Repeated notices ____ · Help ____")}
{row("Other roles", "Role ____ · Upfront work ____ · Recurring work ____ · Checker active ____ · Checker wait ____")}
<h3>First submission · Attach the coded brief separately</h3>
{lines*3}
<h3>Outcome · Circle one and keep all errors</h3>
<p>Unaided correct / incorrect / incomplete / assisted / timed out / interrupted / stopped / disputed / unknown</p>
<p>Resolution, recovery seconds and remaining uncertainty</p>{lines*2}
<p>Zero means observed absence. Leave unavailable measures blank. Strip method, slot, position and timing before separate grading.</p>
<div class="break"></div>
<h2>Matched result · one per slot</h2>
<p>Study version ______ · Slot ____ · Method order ____ · Forms ____ · Interval ____ days</p>
{row("Workbook", "Setup ____ s · First ____ s · Repeat ____ s · Checker ____ s · All-role effort ____ s · Outcome ______")}
{row("Workspace", "Setup ____ s · First ____ s · Repeat ____ s · Checker ____ s · All-role effort ____ s · Outcome ______")}
<p>Record active seconds above. Keep waits and elapsed time alongside. Record the checker separately from the author. Require independent correct repeats with comparable history. Subtract workspace seconds from workbook seconds, then divide by workbook seconds for the relative difference. Preserve negative results. Never impute missing time.</p>
<p>Eligible ____ · Why ____ · Difference ____ s · Relative ____ % · Handoff verified ____</p>
<h3>What would stay, move to someone else or disappear?</h3>{lines*3}
<h3>Across eight assigned slots</h3>
<p>Workbook independent first ____ / 8 · Repeat ____ / 8<br>Workspace independent first ____ / 8 · Repeat ____ / 8<br>Eligible pairs ____ / 8 · Median difference ____ s · Median relative ____ %</p>
<p>List every failed or missing pair, additional errors, unsupported claims, first-position differences and deviations.</p>{lines*2}
<p>Consider a longer study only with all slots accounted for, at least seven eligible pairs, no lower workspace completion in either period and no added errors or unsupported claims in any pair. Pause on a critical trust issue. Otherwise revise. A scheduled return cannot establish demand.</p>""")
