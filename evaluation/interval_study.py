"""Exploratory sensitivity analysis on previously released panels, not a blind score."""
from collections import defaultdict
from fractions import Fraction

from enterprise.watch_math import evaluate
from evaluation.forecast76.score_cycles import forecasts, horizon
from evaluation.forecast76.sealed_cycles import cycles


def errors(split):
    for case in cycles(split):
        cap = case["cap"]
        for n, models in forecasts(case, evaluate):
            error = abs(models["candidate"] - sum(case["cents"])) / cap
            yield horizon(len(case["cents"]) - n), case["family"], error


def study():
    calibration = defaultdict(list)
    for band, _, error in errors("validation"):
        calibration[band].append(error)
    # Upper empirical 90th percentile of prior absolute errors by horizon.
    radius = {key: sorted(rows)[(9*len(rows)-1)//10] for key, rows in calibration.items()}
    result = defaultdict(list)
    for band, family, error in errors("holdout"):
        for key in (band, family, "all"):
            result[key].append((int(error <= radius[band]), 2*radius[band]))
    print("| Segment | Days | Coverage | Mean width / cap |")
    print("|---|---:|---:|---:|")
    for key, rows in sorted(result.items()):
        hits, widths = zip(*rows)
        width = sum(widths, Fraction()) / len(rows)
        print(f"| {key} | {len(rows)} | {sum(hits)/len(rows):.1%} | {float(width):.1%} |")


if __name__ == "__main__":
    study()
