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
