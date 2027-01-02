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
<p class="label">Separate credit plan · 15 April 2025 · USD</p>
<h2 id="pace-heading">Estimated April overage</h2>
<div role="status" aria-atomic="true">
<strong id="pace-cost">${base['projected']}</strong>
<p id="pace-outcome">First over on {base['crossing'].day} April.</p>
<p class="note" id="pace-extra"></p>
<p class="note" id="pace-action">Limit usage to {base['safe']} credits a day from 15 April to stay within plan.</p>
</div></div>
<div hidden id="pace-controls">
<label for="pace-target">Credits per day <strong id="pace-value">520</strong></label>
<input type="range" id="pace-target" min="360" max="520" step="20" value="520">
<label for="pace-wait">Start date <strong id="pace-date">15 April</strong></label>
<input type="range" id="pace-wait" min="0" max="15" value="0" aria-valuetext="15 April">
<div class="presets">
<button type="button" data-rate="400">400 on 15 Apr</button>
<button type="button" data-wait="7" data-rate="400">400 on 22 Apr</button>
<button type="button" data-rate="520">Keep 520</button>
</div>
</div>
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
<details>
<summary>Usage and terms</summary>
<p id="pace-total">Selected plan · {base['baseline']} credits by 30 April.</p>
<p>Daily credits, 1–14 April<br>{daily}.</p>
<p>The plan assumes {base['pace']} credits a day until the selected date, based on the last seven complete days.</p>
<p>Excess credits cost ${base['price']} each. With a minimum of {base['floor']} credits a day for essential work, the last day to cut back is {base['deadline'].day} April. Daily limits round down to hundredths.</p>
<p>Separate simulation. Excludes subscription costs and changes no provider settings.</p>
</details>
</section>"""
