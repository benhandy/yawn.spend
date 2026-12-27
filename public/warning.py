"""Synthetic decisions from the same complete-day snapshots as the private monitor."""
from datetime import date

from enterprise.forecast_evidence import decision
from enterprise.watch_delay import compare
from enterprise.watch_math import evaluate, scenario


def render():
    cases = [scenario(i) for i in range(4)]
    reports = [evaluate(*case) for case in cases]
    choices = compare(*cases[1], "5000")
    first, surge, later, close = reports
    # The fixed copy and the fictional daily log form one reviewed example.
    for (policy, rows, _), count in zip(cases, (7, 14, 21, 30), strict=True):
        expected = ["4500"] * 7 + ["8000"] * 7 + ["5000"] * 16
        if (policy["scope"] != "Northstar / production" or policy["limit"] != "180000"
                or policy["kind"] != "USD" or policy["end"] != "2026-04-30"
                or rows != [[f"2026-04-{i:02d}", v] for i, v in enumerate(expected[:count], 1)]):
            raise ValueError("Revisit the daily evidence behind the public rehearsal")
    if ([r["status"] for r in reports] != ["watch", "projected", "watch", "closed"]
            or surge["crossing"] != "2026-04-26" or choices["now"] != close["used"]):
        raise ValueError("Revisit the warning and close before publishing")
    # Reveal the intervening review using only the charges visible on 11 April.
    policy, rows, _ = cases[1]
    split = evaluate(policy, rows[:10], date(2026, 4, 11))
    call = decision(policy, split)
    if (call.get("state") != "split" or split["method"] != "New level · v1"
            or split["outlook_exact"] != "215500" or split["projected_exact"] != "175500"
            or split["outlook_crossing"] != "2026-04-26"):
        raise ValueError("Recheck the intervening Northstar forecasts")
    return f"""<section id="warning" aria-label="Simulated budget monitoring">
<p class="label bill-start">Northstar · Production · 1–30 April 2026 · $180,000 USD budget</p>
<div id="watch-dates" role="group" aria-label="Simulated review date" hidden>
<button data-stage="0">8 Apr</button><button data-stage="split">11 Apr</button><button data-stage="1">15 Apr</button>
<button data-stage="2">22 Apr</button><button data-stage="3">Close</button>
</div>
<div id="watch-result" role="status" aria-atomic="true">
<div data-snapshot="0" hidden>
<div><h2>{first['projected']} projected</h2>
<p>On track if this pace holds.</p></div>
<div><p class="label">8 April · First review</p>
<p>{first['used']} spent through 7 April. No change needed yet.</p></div>
</div>
<div data-snapshot="split" hidden>
<div><h2>{call['title']}</h2>
<p class="case-line">Last 3 days <strong>{call['selected']}</strong></p>
<p class="case-line">Last 7 days <strong>{call['recent']}</strong></p></div>
<div><p class="label">11 April · {split['used']} recorded</p>
<p>Check whether the higher charges will continue. The weekly average still includes four cheaper days.</p></div>
</div>
<div data-snapshot="1">
<div><h2>Projected overage · {surge['excess']}</h2>
<p>At this pace, spending would exceed budget on <strong>26 April</strong> and reach {surge['projected']} by month end.</p>
<p class="note">All {len(surge['scenarios'])} scenarios exceed budget. Check what changed on 8 April.</p></div>
<div><p class="label">15 April · Owner review</p>
<p>Can IT defer enough work to reach $5,000 a day?</p>
<div class="watch-options" role="group" aria-label="Model a daily target of 5,000 dollars" hidden>
<button data-delay="0">Start 15 Apr</button><button data-delay="7">Start 22 Apr</button></div>
<p data-impact="0" hidden><strong>{choices['now']} projected</strong> at $5,000 a day from 15 April.</p>
<p data-impact="7" hidden><strong>{choices['later']} projected</strong> if the change waits until 22 April. That’s {choices['difference']} more than starting on 15 April and {choices['over']} over budget.</p>
</div></div>
<div data-snapshot="2" hidden>
<div><h2>{later['projected']} projected</h2>
<p>Back within budget if the latest pace holds.</p></div>
<div><p class="label">22 April · {later['used']} recorded</p>
<p>The owner asked IT to defer optional work. Check whether the lower charges persist.</p></div>
</div>
<div data-snapshot="3" hidden>
<div><h2>{close['used']} at close</h2>
<p>April finished {close['remaining']} under budget.</p></div>
<div><p class="label">1 May · 30 complete days</p>
<p>The 22 April forecast matched the close. Lower charges alone don’t prove savings.</p></div>
</div>
<details><summary>Recorded charges and assumptions</summary>
<p data-basis="0" hidden>1–7 April · $4,500 a day. The forecast holds that pace through 30 April.</p>
<div data-basis="split" hidden>
<p>{split['used']} recorded through 10 April. Spending rose from $4,500 to $8,000 a day on 8 April.</p>
<p>20 days remain. The three-day pace suggests {split['outlook']} at close. The seven-day average of {split['pace']} suggests {split['projected']}.</p></div>
<div data-basis="1">
<p>{surge['used']} recorded through 14 April. Daily charges rose from $4,500 on 1–7 April to $8,000 on 8–14 April.</p>
<p>At most {surge['sustainable']} a day fits the remaining budget. Waiting assumes another week at $8,000 a day before switching to $5,000.</p>
<p>Scenarios range from {surge['lower']} to {surge['upper']}. Actual spend may fall outside this range.</p></div>
<p data-basis="2" hidden>Daily charges fell to $5,000 on 15 April and held through 21 April. The forecast assumes another nine days at that pace.</p>
<div data-basis="3" hidden>
<p>Daily charges · 1–7 April $4,500 · 8–14 April $8,000 · 15–30 April $5,000.</p>
<p>15 April forecast · {surge['projected']}. Recorded spend fell below the lowest scenario of {surge['lower']}.</p></div>
</details></div>
<p class="note">Simulation · Complete UTC days only. No alerts sent or limits changed.</p>
</section>""" + batch_example()


def batch_example():
    """Use the private comparison on a fixed fictional UTC snapshot. No live source."""
    from datetime import timedelta
    from enterprise.workload import scenario as project

    policy = dict(scope="Aster / compute", kind="USD", limit="310000", rate="",
                  start="2026-06-01", end="2026-06-24", threshold=90, paused=False, freshness=0)
    today = date(2026, 6, 15)
    rows = [[str(today - timedelta(days=i)), "70000" if i == 1 else "10000"]
            for i in range(14, 0, -1)]
    result = evaluate(policy, rows, today)
    job = dict(day=rows[-1][0], as_of=str(today), recorded="70000", amount="60000",
               basis="owner", status="finished")
    done, replay = [project(policy | dict(workload=w), rows, result, today)
                    for w in (job, job | dict(status="recurring", next="2026-06-21"))]
    if (done.get("exact"), replay.get("exact"), result["outlook_exact"]) != (
            "300000", "360000", "2700000/7"):
        raise ValueError("Recheck the batch schedule and daily charges.")
    return f"""<section id="batch" aria-label="Fictional workload comparison">
<p class="label">Aster · Compute · Separate USD budget · 1–24 June 2026</p>
<div class="batch-grid">
<div><h2>Can we afford a rerun?</h2>
<p>{result['used']} spent through 14 June · $310,000 budget · {result['outlook']} projected at last week’s pace.</p>
<p class="note">The owner attributes $60,000 to one model evaluation. Check for retries first.</p></div>
<div>
<div role="group" aria-label="Owner assumption" id="batch-options" hidden>
<button data-repeat="0">Finished</button><button data-repeat="1">One more run</button>
</div>
<div role="status" aria-atomic="true">
<div data-job="0"><strong>{done['impact']}</strong>
<p>{done['close']} projected without a rerun.</p></div>
<div data-job="1"><strong>{replay['impact']}</strong>
<p>{replay['close']} projected with a rerun on 21 June.</p></div>
</div>
<details><summary>Workload assumptions</summary>
<p>Daily charges · 1–13 June $10,000 · 14 June $70,000.</p>
<p>The last week cost $130,000. That pace projects $185,714.29 more by 24 June.</p>
<p>Both alternatives keep every recorded charge and assume {done['pace']} a day for other work. A rerun would cost {replay['portion']}.</p></details>
</div></div>
<p class="note">The original warning stays open. Both plans depend on the owner’s estimate.</p></section>"""
