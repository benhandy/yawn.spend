"""Static April credit-plan exercise, computed by the existing offline planner."""
import json
from html import escape
from types import SimpleNamespace

from forecast import read_usage
from planner import Workspace


def line(points, key):
    # SVG coordinates in hundredths of a day and whole demo credits.
    return " ".join(f"{p['day'].day * 100},{14400 - int(p[key])}" for p in points)


def scenarios():
    workspace = Workspace(*read_usage(SimpleNamespace(demo=True, api=False)), demo=True)
    base = workspace.evaluate({"wait": 0, "target": "520"})
    observed = base["through"].day
    choices = {}
    for target in range(360, 521, 20):
        for wait in range(base["days"]):
            case = workspace.evaluate({"wait": wait, "target": str(target)})
            cost = next(w for w in case["waits"] if w["wait"] == wait)
            # The projection is linear on either side of the intervention.
            path = case["points"][observed - 1:]
            choices[f"{target}-{wait}"] = {
                "finish": case["finish"], "cost": case["planned"],
                "over": case["first"].day if case["first"] else None,
                "safe": case["safe"], "feasible": case["feasible"],
                "extra": cost["delta"], "start": case["start"].day,
                "path": line([path[0], path[wait], path[-1]], "exactPlan"),
            }
    return base, choices


def render():
    base, choices = scenarios()
    data = escape(json.dumps(choices, separators=(",", ":")))
    observed = base["points"][:base["through"].day]
    history = line(observed, "exact")
    initial = choices["520-0"]["path"]
    daily = ", ".join(p["daily"] for p in observed)
    return f"""<section id="forecast" class="pace" aria-labelledby="pace-heading" data-cases="{data}">
<div>
<p class="label">Separate fictional credit plan · 15 April 2025</p>
<h2 id="pace-heading">Will the allowance last?</h2>
<p>At {base['pace']} credits a day, usage would first exceed the allowance on
<strong>{base['crossing'].day} April</strong>. Try 400 a day, then see what a week’s delay costs.</p>
<figure>
<figcaption>{base['used']} credits used through 14 April · {base['remaining']} left</figcaption>
<div class="pace-plot">
<span>{base['allowance']} included</span>
<svg viewBox="0 0 3000 14400" preserveAspectRatio="none" aria-hidden="true">
<path d="M0 2400H3000 M1400 0V14400" class="pace-rule"/>
<polyline points="{history}"/>
<polyline class="pace-base" visibility="hidden" points="{initial}"/>
<polyline id="pace-path" points="{initial}"/>
</svg></div>
<div class="pace-axis"><span>1 Apr</span><span>14 Apr</span><span>30 Apr</span></div>
<div class="pace-key"><span>Observed</span><span>Projected</span><span id="pace-key-base" hidden>Unchanged pace</span></div>
</figure>
</div>
<div>
<div hidden id="pace-controls">
<label for="pace-target">Credits per day <strong id="pace-value">520</strong></label>
<input type="range" id="pace-target" min="360" max="520" step="20" value="520">
<label for="pace-wait">Start on <strong id="pace-date">15 April</strong></label>
<input type="range" id="pace-wait" min="0" max="15" value="0" aria-valuetext="15 April">
<div class="presets">
<button type="button" data-rate="400">400 today</button>
<button type="button" data-wait="7" data-rate="400">400 in a week</button>
<button type="button" data-rate="520">Keep 520</button>
</div></div>
<div role="status" aria-atomic="true">
<span>Estimated April overage · USD</span>
<strong id="pace-cost">${base['projected']}</strong>
<p id="pace-outcome">{base['baseline']} credits by 30 April. First over on {base['crossing'].day} April.</p>
<p class="note" id="pace-extra"></p>
<p class="note" id="pace-action">Stay at or below {base['safe']} credits a day from 15 April to fit.</p>
</div>
</div>
<details>
<summary>Check the usage and assumptions</summary>
<p>Daily credits, 1–14 April in order<br>{daily}.</p>
<p>The last seven complete days average {base['pace']} credits. The partial day on
15 April is excluded. At that pace through 30 April, {base['baseline']} credits
would cost ${base['projected']} above the allowance at ${base['price']} per excess credit.</p>
<p>Usage continues at {base['pace']} a day until the selected date.
If essential work needs at least {base['floor']} a day, the last day to switch
and still fit is {base['deadline'].day} April. Daily limits round down to hundredths.</p>
<p>This simulation excludes subscription costs. It changes no provider settings
and shares no credits or charges with the billing review or agent capacity example.</p>
</details>
</section>"""
