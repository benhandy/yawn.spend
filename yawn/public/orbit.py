"""Render two fixed, independent Orbit cases with the workspace's pure calculations."""
from datetime import date, timedelta

from enterprise import close_math, watch_math


def production():
    # Same third cycle as enterprise/stage_cycles.cjs. No access to stored records.
    dates = [date(2025, 2, 26) + timedelta(days=i) for i in range(28)]

    def source(kind):
        lines = [close_math.HEADER]
        for i, day in enumerate(dates):
            provider = "ALL" if kind == "usage" else ("Pine", "Harbor")[i % 2]
            amount = 9400 if kind == "statement" and i == 27 else 7000
            lines.append(f"{kind},{kind}3,Orbit,Production,{dates[0]},{dates[-1]},USD,service,"
                         f"{day},{provider},L{i},{amount}")
        return "\n".join(lines) + "\n"

    pair = close_math.compare(source("usage"), source("statement"))
    if (pair["usage"]["total"], pair["statement"]["total"], pair["difference"],
            close_math.differences(pair)) != (
            "196000", "198400", "2400",
            [dict(date="2025-03-25", usage=29, statement="29", difference="+2400")]):
        raise ValueError("Recheck the Orbit Production cycle and source rows.")
    return pair


def research():
    # Freeze the rolling stage_flow.cjs correction at an explicit 14-day cutoff.
    policy = dict(scope="Orbit / Research", start="2026-04-01", end="2026-04-30",
                  kind="USD", limit="180000", rate="", threshold=95, paused=False, freshness=0)
    rows = [[f"2026-04-{d:02d}", "4500" if d <= 7 else "8000"] for d in range(1, 15)]
    issued = watch_math.evaluate(policy, rows, date(2026, 4, 15))
    revised = watch_math.evaluate(policy, [[rows[0][0], "4100"], *rows[1:]], date(2026, 4, 15))
    if (issued["used"], issued["outlook_exact"], issued["projected_exact"],
            revised["used"], revised["projected_exact"], revised["outlook_exact"],
            revised["method"], revised["scenarios"][0]["path"]) != (
            "$87,500", "215500", "215500", "$87,100", "215100", "264500", "Trend · v1",
            [str(87100 + 8650*i + 325*i*(i-1)//2) for i in range(1, 17)]):
        raise ValueError("Recheck the Orbit Research correction and forecast paths.")
    return issued, revised


def render():
    pair = production()
    old, new = research()
    return f"""<section id="orbit" aria-label="Orbit · Two separate fictional accounts">
<div><p class="label">Orbit Production · Fictional USD · 26 Feb – 25 Mar 2025</p>
<h2>${int(pair['difference']):,} unexplained</h2>
<p>Only 25 March differs. Request itemised usage before approving payment.</p>
<details><summary>Statement and usage</summary>
<p>Service charges · ${int(pair['statement']['total']):,} billed, ${int(pair['usage']['total']):,} recorded.</p>
<p>25 March · row 29 · L27<br>Harbor billed $9,400 (statement3). Usage across all providers was $7,000 (usage3).</p>
<p>Rows 2–28 agree. The combined usage file cannot establish that Harbor caused the gap.</p></details></div>
<div><p class="label">Orbit Research · Fictional USD · 1–30 April 2026</p>
<h2>Budget at risk</h2>
<p>Both forecasts still exceed the $180,000 budget after a $400 correction. Check the next scheduled run.</p>
<details><summary>Correction and forecasts</summary>
<p>Through 14 April · recorded spend fell from {old['used']} to {new['used']}.</p>
<p>1 April · row 2 changed from $4,500 to $4,100. Daily charges stayed at $4,500 on 2–7 April and $8,000 on 8–14 April.</p>
<p>The original estimate was {old['projected']}. Recent pace now suggests {new['projected']}. The selected method switched to Trend, projecting {new['outlook']}. A single jump can look like sustained growth.</p></details></div>
</section>"""
