"""Supplementary rolling-origin score. Use only fresh, complete prefixes before breach."""
from collections import defaultdict
from datetime import timedelta
from fractions import Fraction
import json

from enterprise.watch_math import evaluate
from evaluation.reliability88.replay import START, terms
from .blind.generator import cases


def forecasts(kind, limit, releases):
    places = 2 if kind == "USD" else 6
    scale = 10**places

    def decimal(value):
        return f"{value // scale}.{value % scale:0{places}d}"

    policy = terms(1, 3) | dict(kind=kind, limit=decimal(limit))
    for day, values in releases:
        if day != len(values) or not 3 <= day < 30 or sum(values) > limit:
            continue
        rows = [[str(START + timedelta(days=i)), decimal(v)] for i, v in enumerate(values)]
        result = evaluate(policy, rows, START + timedelta(days=day))
        pace = Fraction(sum(values[-7:]), min(7, day))
        assert Fraction(result["projected_exact"]) * scale == sum(values) + (30-day)*pace
        yield day, dict(selected=Fraction(result["outlook_exact"])*scale,
                        week=sum(values) + (30-day)*pace,
                        cycle=Fraction(sum(values)*30, day))


def summarize(rows):
    n = len(rows)
    return dict(n=n, direction=sum(correct for _, _, correct in rows),
                absolute=str(sum(abs(error) for error, _, _ in rows)/n),
                bias=str(sum(error for error, _, _ in rows)/n),
                percent_budget=round(float(sum(abs(error)/budget for error, budget, _ in rows)*100/n), 3))


def run():
    groups = defaultdict(list)
    for record in cases():
        unit = record["kind"]
        scale = 100 if unit == "USD" else 1000000
        limit = record["limit"]
        predictions = list(forecasts(unit, limit, record["releases"]))
        close = sum(record["truth"])
        for day, models in predictions:
            for name, estimate in models.items():
                error = (estimate - close)/scale
                correct = (estimate > limit) == (close > limit)
                for group in ("all", record["family"], record["mode"], f"stage-{(day-1)//10+1}"):
                    groups[f"{unit}/{group}/{name}"].append((error, Fraction(limit, scale), correct))
    return {name: summarize(rows) for name, rows in groups.items()}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
