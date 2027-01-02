"""Reject deferrals on the first delayed true notice. Never fit on outcomes."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
from pathlib import Path
from statistics import median
import sys

from .replay import cases, panel, projections


def conflict(values, limit):
    """Diagnostic vetoes only. All recorded usage contributes in every method."""
    n = len(values)
    used = sum(values)
    left = 30-n
    week = values[-7:]
    peak = max(week)
    other = Fraction(sum(week)-peak, 6)
    weekday = sum(week[i % 7] for i in range(left))
    return {
        "confirm_next": True,
        "straight_line": used*30 <= n*limit,
        "weekday": used+weekday <= limit,
        "median": used+left*median(week) <= limit,
        "isolated_spike": peak > 2*median(week) and used+left*other <= limit,
        "median_and_sheet": used+left*median(week) <= limit and used*30 <= n*limit,
    }


def compare(original, released, source):
    flags = defaultdict(Counter)
    risk = defaultdict(Counter)
    vetoes = defaultdict(list)
    counts = Counter()
    hours = []
    for row, new, case in zip(original, released, source(), strict=True):
        assert row["id"] == case["id"] == new["id"]
        for first, second in zip(row["events"], new["events"], strict=True):
            if first != second:
                assert first["notice"].startswith("Risk increased")
                assert second["notice"].startswith("Outlook over budget")
                assert first["status"] == "projected"
                assert first | dict(notice=second["notice"], reason=second["reason"]) == second
                counts["clarified"] += 1
                counts["clarified_within"] += row["crossing"] is None
        signals = projections(row["events"])
        over = row["crossing"] is not None
        if over:
            amount = row["close"]-row["limit"]
            unit = risk[row["unit"]]
            unit["excess"] += amount
            if signals:
                hours.append(row["hours"])
                unit["flagged"] += amount
                if row["hours"] > 48:
                    unit["three_dates"] += amount
            if row["close"]*10 >= row["limit"]*11:
                counts["material"] += 1
                counts["material_hit"] += bool(signals)
        if not signals:
            continue
        if not over:
            for idx, event in enumerate(signals):
                flags["repeat" if idx else "first"][event["reason"]] += 1
        e = signals[0]
        # Actual thresholds, corrections, urgency, scheduled work and response
        # windows are never subject to these diagnostic alternatives.
        if not e["reason"].startswith(("Both the outlook", "The trend")):
            continue
        assert e["days"] >= 10 and not e["corrected"] and not e["urgent"]
        values = next(x[-1] for x in case["releases"] if len(x[-1]) == e["days"])
        scale = 100 if row["unit"] == "USD" else 1000000
        assert Fraction(sum(values), scale) <= Fraction(row["limit"], scale)
        for name, flag in conflict(values, row["limit"]).items():
            if flag:
                vetoes[name].append([case["id"], e["at"], over])
    counts["median_hours"] = median(hours)
    return dict(counts=counts, exposure_atomic=risk, reasons=flags, vetoes=vetoes)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    for name, source in (("original", cases), ("variable", panel)):
        def read(folder):
            return json.loads((Path(folder)/f"{name}.json").read_text())
        report = compare(read(sys.argv[1]), read(sys.argv[2]), source)
        (Path(sys.argv[2])/f"{name}-audit.json").write_text(json.dumps(report, indent=2))
        print(name, report["counts"], dict(report["exposure_atomic"]))
        for method, cases_vetoed in report["vetoes"].items():
            print(method, Counter("over" if item[-1] else "within" for item in cases_vetoed))
