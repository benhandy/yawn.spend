"""Frozen synthetic USD cycles. Generate without importing any product code."""

import hashlib
import json
import random
from calendar import monthrange
from datetime import date, timedelta

FAMILIES = (
    "steady",
    "variable_trend",
    "level_shift",
    "weekly",
    "isolated_outlier",
    "intermittent",
    "temporary_project",
    "volatile",
    "late_surprise",
    "compound",
)
SPLITS = {"validation": 2021, "holdout": 2023}
REPEATS = 2


def amount_series(family, start, size, rng, base):
    """Latent daily multipliers, with independent daily noise and a cent floor."""
    direction = rng.choice([-1, 1])
    slope = direction * rng.uniform(0.4, 1.35)
    bend = rng.uniform(-0.65, 0.65)
    pivot = rng.randrange(4, size - 4)
    shift = rng.choice([rng.uniform(0.12, 0.75), rng.uniform(1.3, 2.65)])
    weekend = rng.choice([rng.uniform(0.02, 0.55), rng.uniform(1.3, 2.3)])
    weekday = rng.randrange(7)
    weekly_peak = rng.uniform(1, 2.5)
    spike = rng.randrange(size)
    spike_size = rng.uniform(3.5, 12)
    idle_probability = rng.uniform(0.28, 0.78)
    duration = rng.randrange(2, 9)
    surprise = size - rng.randint(1, 4)
    surge = rng.choice([0, 0.08, rng.uniform(3, 8)])
    volatility = rng.uniform(0.025, 0.23)
    state = 0
    for i in range(size):
        t = i / (size - 1)
        dow = (start + timedelta(days=i)).weekday()
        mult = 1
        if family in ("variable_trend", "compound"):
            mult *= max(0.08, 1 + slope * (t - 0.5) + bend * t * (1 - t))
        if family in ("level_shift", "compound") and i >= pivot:
            mult *= shift
        if family in ("weekly", "compound"):
            mult *= weekend if dow >= 5 else 1
            if dow == weekday:
                mult *= weekly_peak
        if family == "isolated_outlier" and i == spike:
            mult *= spike_size
        if family == "intermittent":
            mult *= 0 if rng.random() < idle_probability else 1 / (1 - idle_probability)
        if family == "temporary_project" and pivot <= i < pivot + duration:
            mult *= shift
        if family == "volatile":
            state = 0.65 * state + rng.gauss(0, 0.46)
            mult *= max(0, 1 + state)
        if family == "late_surprise" and i >= surprise:
            mult *= surge
        yield max(0, round(base * mult * rng.gauss(1, volatility)))


def cycles(split):
    # Different synthetic businesses each month. Set caps before sampling usage.
    for month_index in range(24):
        year = SPLITS[split] + month_index // 12
        month = month_index % 12 + 1
        start = date(year, month, 1)
        size = monthrange(year, month)[1]
        for family in FAMILIES:
            for replicate in range(REPEATS):
                key = f"sealed76/{split}/{start}/{family}/{replicate}"
                rng = random.Random(hashlib.sha256(key.encode()).digest())
                base = rng.choice([59, 250, 1650, 7200, 22000, 156000])
                cap = round(base * size * rng.uniform(0.65, 1.45))
                values = list(amount_series(family, start, size, rng, base))
                yield dict(id=key, family=family, start=str(start), cap=cap, cents=values)


def encoded(split):
    return "".join(json.dumps(row, sort_keys=True) + "\n" for row in cycles(split)).encode()


if __name__ == "__main__":
    from pathlib import Path

    for name in SPLITS:
        data = encoded(name)
        Path(f"{name}.jsonl").write_bytes(data)
        print(hashlib.sha256(data).hexdigest(), name)
