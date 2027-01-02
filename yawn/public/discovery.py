"""Package a fictional closed-day replay. No Django, workspace or remote input."""
from datetime import date, timedelta
import json
from pathlib import Path

from enterprise.watch_math import evaluate
from enterprise.watch_priority import transition
from .forecast_walk import stories
from .portable import ROOT, digest, encode

START = date(2026, 4, 1)
DAY = timedelta(days=1)
BUDGET = 180000
GROWTH = [4500] * 7 + [8000] * 23
CASES = {
    "Growth": GROWTH,
    "Steady": [5500] * 30,
    "Late surge": [5600] * 27 + [31000] * 3,
    "Short spike": [4500] * 7 + [8000] * 7 + [4200] * 16,
    "Hard cap": GROWTH[:25] + [4500] + [0] * 4,
}


def replay(amounts, lag):
    """Arrival at midnight after close plus lag whole days. No backdating."""
    policy = dict(scope="Northstar / production", start=str(START), end="2026-04-30",
                  limit=str(BUDGET), kind="USD", threshold=95, freshness=0)
    old = dict(result={}, policy={}, active=False, acknowledged=False, peak=0)
    events = {}
    rows = []
    for i, amount in enumerate(amounts):
        rows.append([str(START + i * DAY), str(amount)])
        result = evaluate(policy, rows, START + (i + 1 + lag) * DAY)
        old = transition(old, policy, result) | dict(policy=policy, result=result)
        event = dict(day=i + 1, used=result["used"], percent=result["utilized"],
                     detail=result["detail"], reason=old["rationale"], outlook=result["outlook"])
        if result["outlook"]:
            events.setdefault("forecast", event)
        if result["status"] == "projected":
            events.setdefault("risk", event)
        if old["actionable"] and result["status"] in ("projected", "over", "threshold"):
            events.setdefault("action", event)
        if result["status"] == "stale":
            events.setdefault("hold", event)
    return events


def render():
    folder = Path(__file__).parent
    data = {name: dict(amounts=values, arrivals=[replay(values, lag) for lag in (0, 1, 2, 3, 7)])
            for name, values in CASES.items()}
    code = "const cases=" + json.dumps(data, separators=(",", ":")) + ";\n"
    code += (folder / "discovery.js").read_text()
    code += "\nconst stories=" + json.dumps(stories(), separators=(",", ":")) + ";\n"
    code += (folder / "forecast_walk.js").read_text()
    style = (folder / "discovery.css").read_text().replace("FONT", encode((ROOT / "web/inter.woff2").read_bytes()))
    policy = ("default-src 'none'; img-src data:; font-src data:; base-uri 'none'; form-action 'none'; "
              f"style-src {digest(style)}; script-src {digest(code)}")
    html = (folder / "discovery.html").read_text()
    return (html.replace("POLICY", policy).replace("MARK", encode((ROOT / "web/mark.svg").read_bytes()))
            .replace("STYLE", style).replace("SCRIPT", code)).encode()


if __name__ == "__main__":
    path = ROOT / "reports/discovery.html"
    path.parent.mkdir(exist_ok=True)
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError("Use a regular report directory and output file.")
    path.write_bytes(render())
    print(path)
