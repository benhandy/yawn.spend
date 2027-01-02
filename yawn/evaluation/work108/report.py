"""Secondary matched diagnostics from the frozen panel. No production imports."""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import accumulate
import json
from pathlib import Path
from random import Random
from statistics import median
import sys


def summarize(folder):
    def records(stem):
        with (folder / (stem + ".jsonl")).open() as source:
            yield from map(json.loads, source)

    checks, forecasts = records("audit"), records("with")
    counts = Counter()
    weighted = defaultdict(Counter)
    errors = defaultdict(list)
    paired = defaultdict(list)
    for cycle in records("cycles"):
        prices, limit = cycle["values"], cycle["cap"]
        close = sum(prices)
        breach = next((i for i, v in enumerate(accumulate(prices)) if v > limit), None)
        material = close * 10 >= limit * 11
        counts["material"] += material
        counts["cycles"] += 1
        kind = cycle["policy"]["kind"]
        excess = max(0, close-limit)
        weighted[kind]["excess"] += excess
        first = None
        for _ in cycle["checks"]:
            event, forecast = next(checks), next(forecasts)
            assert event["same"] and event["old"] == event["new"]
            assert event["group"] == cycle["group"] and event["quality"] == cycle["quality"]
            assert event["breach"] == breach
            if forecast["notice"] and forecast["status"] == "projected":
                counts["raw_projection_notices"] += 1
                counts["raw_false_projection_notices"] += breach is None
            if (first is None and event["valid"] and event["new"]
                    and forecast["status"] in ("projected", "threshold")):
                first = event["t"]
            if not event["eligible"]:
                continue
            estimates = event["estimate"]
            for key in ("primary", "sheet", "supplement"):
                # Convert only the final error ratios to floating point for statistics.
                errors[key].append(float(abs(Fraction(estimates[key])-close) / limit))
            paired[cycle["group"]].append(errors["supplement"][-1]-errors["primary"][-1])
        counts["false_cycles"] += first is not None and breach is None
        if first is not None and breach is not None:
            counts["hit"] += 1
            counts["material_hit"] += material
            weighted[kind]["flagged"] += excess
            for days in (1, 3, 7):
                if breach-first >= days:
                    counts[f"d{days}"] += 1
                    weighted[kind][f"d{days}"] += excess
    assert next(checks, None) is next(forecasts, None) is None
    assert counts["cycles"] == 4800 and counts["hit"] == 3318 and counts["false_cycles"] == 567
    # Resample independent histories and matched quartets as intact clusters.
    strata = [[(sum(v), len(v)) for k, v in paired.items() if (k < 3200) == standalone]
              for standalone in (True, False)]
    rng = Random(108)
    samples = []
    for _ in range(1000):
        draws = [row for group in strata for row in rng.choices(group, k=len(group))]
        samples.append(100*sum(v for v, _ in draws)/sum(n for _, n in draws))
    samples.sort()
    return dict(counts=counts, exposure_atomic=weighted, delta_points_95=[samples[24], samples[974]],
                median_error_percent={k: 100*median(v) for k, v in errors.items()},
                above_25_percent={k: sum(x > .25 for x in v) for k, v in errors.items()})


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2))
