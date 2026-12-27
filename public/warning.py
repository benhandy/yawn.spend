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
<p>The first seven days cost $4,500 each. If that pace holds, April stays within budget.</p></div>
<div><p class="label">8 April · On track</p><p>{first['used']} spent through 7 April.
{first['remaining']} left for 23 days.</p><p class="note">Simulated import · 7 complete days. Repeated files add no charges. Corrections wait for owner review. Check 11 April after three higher days.</p></div>
</div>
<div data-snapshot="split" hidden>
<div><h2>{call['title']}</h2>
<p class="case-line">Last 3 days <strong>{call['selected']}</strong></p>
<p class="case-line">Last 7 days <strong>{call['recent']}</strong></p>
<details><summary>Check the estimates</summary>
<p>1–7 April · $4,500 a day. 8–10 April · $8,000 a day.</p>
<p>{split['used']} recorded + 20 days at $8,000 = {split['outlook']}.</p>
<p>{split['used']} recorded + 20 days at {split['pace']} = {split['projected']}.</p>
<p>Both use the same charges. Neither guarantees a result.</p></details></div>
<div><p class="label">11 April · {split['used']} recorded</p>
<p>Will the last three days repeat?</p>
<p>At $8,000 a day, spending would cross the budget on 26 April. The seven-day average still includes four cheaper days.</p>
<p class="note">Check upcoming work with IT. Choose 15 April to see which pace continued.</p></div></div>
<div data-snapshot="1">
<div><h2>Projected overage · {surge['excess']}</h2>
<p>Four more days at $8,000 put both estimates over budget. At that pace, spending crosses the budget on
<strong>26 April</strong> and reaches {surge['projected']} by month end.</p>
<p class="note">Daily charges rose from $4,500 on 1–7 April to $8,000 on 8–14 April.
Check usage and rates before assigning a cause.</p>
<p class="note">All {len(surge['scenarios'])} scenarios exceed budget · {surge['lower']} to {surge['upper']}. A bigger shift can take April outside this range.</p></div>
<div><p class="label">15 April · Simulated warning to the owner</p>
<p>{surge['used']} spent through 14 April. The remaining {surge['remaining']} allows
{surge['sustainable']} a day for 16 days.</p>
<div class="watch-options" role="group" aria-label="Model a daily target of 5,000 dollars" hidden>
<button data-delay="0">Try $5,000 a day</button><button data-delay="7">Wait a week</button></div>
<p data-impact="0" hidden>Starting 15 April would bring the projection to <strong>{choices['now']}</strong>.
See 22 April for the follow-up.</p>
<p data-impact="7" hidden>Seven more days at $8,000 before switching to $5,000 would mean
<strong>{choices['later']}</strong> at close. That’s {choices['difference']} more than acting now and {choices['over']} over budget.</p>
</div></div>
<div data-snapshot="2" hidden>
<div><h2>{later['projected']} projected</h2>
<p>In this follow-up, the owner acted on 15 April and asked IT to defer optional work. The following seven days came in at $5,000 each.</p></div>
<div><p class="label">22 April · Back within budget at this pace</p>
<p>{later['used']} spent through 21 April. {later['remaining']} left for nine days.</p>
<p class="note">The forecast assumes $5,000 a day continues. Check the close before drawing conclusions.</p></div>
</div>
<div data-snapshot="3" hidden>
<div><h2>{close['used']} at close</h2>
<p>April finished {close['remaining']} under budget. The lower charges don’t establish why spending changed or prove savings.</p></div>
<div><p class="label">1 May · All 30 days recorded</p>
<p>On 15 April we projected {surge['projected']}. The 22 April estimate of {later['projected']} matched the close. April ended below even the lowest 15 April scenario of {surge['lower']}.</p>
<p class="note">Seven days at $4,500, seven at $8,000 and sixteen at $5,000.</p></div>
</div></div>
<p class="note">Simulated dates · Complete UTC days · Estimates assume the selected pace continues.
No messages sent or provider settings changed.</p>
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
<div><h2>Will the job run again?</h2>
<p>Aster spent <strong>{result['used']}</strong> of $310,000 through 14 June. The last week puts the closing estimate at {result['outlook']}.</p>
<p>One day cost $70,000. The owner attributes $60,000 to a model evaluation. Check for late charges and retries before acting.</p></div>
<div>
<div role="group" aria-label="Owner assumption" id="batch-options" hidden>
<button data-repeat="0">Finished</button><button data-repeat="1">One more run</button>
</div>
<div role="status" aria-atomic="true">
<div data-job="0"><p class="label">If the job is finished</p><strong>{done['impact']}</strong>
<p>{done['close']} at close. The other work continues at {done['pace']} a day.</p></div>
<div data-job="1"><p class="label">If it runs once more on 21 June</p><strong>{replay['impact']}</strong>
<p>{replay['close']} at close. One more run adds {replay['portion']}.</p></div>
</div>
<details><summary>Check the figures</summary>
<p>1–13 June · $10,000 each day. 14 June · $70,000. Total · {result['used']}.</p>
<p>The last seven days cost $130,000. Extending that average for ten days adds about $185,714.29.</p>
<p>Excluding the job from future pace leaves $70,000 ÷ 7 = $10,000 per day. Ten days add $100,000 before any rerun. All recorded spending stays in both estimates.</p></details>
</div></div>
<p class="note">The original warning stays open. Both outcomes depend on the owner’s assumption.</p></section>"""
