"""Fixed synthetic USD cycles. No application dependencies, no feedback from forecasts."""

import json
from datetime import date, timedelta
from itertools import accumulate
from pathlib import Path
from random import Random

FAMILIES = (
    "steady", "volatile", "weekdays", "ramp", "decline", "step_up", "step_down",
    "pulse", "batch", "sparse", "pause", "launch", "cluster", "boundary",
    "last_day_flat", "last_day_shock",
)


def stream(rng, family, start, length, rate):
    switch = rng.randint(length // 3, 2 * length // 3)
    day = rng.randrange(7)
    state = False
    for i in range(length):
        dow = (start.weekday() + i) % 7
        if rng.randrange(5) == 0:
            state = not state
        factor = {
            "steady": 100,
            "volatile": rng.randrange(201),
            "weekdays": 130 if dow < 5 else 22,
            "ramp": 35 + 130 * i // length,
            "decline": 165 - 130 * i // length,
            "step_up": 55 if i < switch else 155,
            "step_down": 155 if i < switch else 55,
            "pulse": 75 + (8 * length if i == switch else 0),
            "batch": 520 if dow == day else 30,
            "sparse": 400 if rng.randrange(4) == 0 else 0,
            "pause": 0 if switch <= i < switch + length // 4 else 130,
            "launch": 0 if i < switch else 205,
            "cluster": 155 if state else 45,
        }.get(family, 100)
        yield rate * factor * rng.randint(82, 118) // 10000


def case(seed, idx, family, origin):
    rng = Random(seed + 1009 * idx + 87157 * min(14, FAMILIES.index(family)))
    start = origin + timedelta(days=rng.randrange(310))
    length = rng.choice([14, 21, 28, 29, 30, 31, 35, 42])
    rate = rng.choice([70, 845, 12345, 69555, 210000])
    cap = rate * length * rng.randint(65, 145) // 100
    values = list(stream(rng, family, start, length, rate))
    threshold = (80, 90, 95)[idx % 3]
    if family.startswith("last_day"):
        cap = sum(values[:-1]) * 5 // 4
        values[-1] = 0 if family.endswith("flat") else cap // 2
    if family == "boundary":
        cap = rate * length // 100 * 100
        values = [cap * threshold // 100 // (length - 2)] * (length - 2)
        values[-1] += cap * threshold // 100 - sum(values)
        values.extend([cap - sum(values), (idx // 3) % 3])
    mode = ("on_time", "batch_delay", "outage", "revision", "late_revision")[idx // 3 % 5]
    release = list(range(1, length + 1))
    outage = rng.randint(3, length - 7)
    if mode in ("outage", "late_revision"):
        for i in range(outage, outage + 5):
            release[i] = outage + 6
    if mode == "batch_delay":
        release = [min(length + 2, i + rng.randrange(4)) for i in release]
    release = list(accumulate(release, max))
    correction = None
    if "revision" in mode:
        index = rng.randint(1, length // 2)
        correction = [index, release[index] + 3, 0 if idx % 2 else values[index] + cap // 4]
    return dict(id=f"{start}-{family}-{idx:02}", family=family, start=str(start),
                cents=values, cap=cap, threshold=threshold, feed=mode,
                release=release, correction=correction)


def snapshots(case):
    values = case["cents"]
    change = case["correction"]
    for day in range(1, max(len(values), case["release"][-1]) + 1):
        shown = values[:sum(t <= day for t in case["release"])]
        if change and change[0] < len(shown) and day < change[1]:
            shown[change[0]] = change[2]
        yield day, shown


def truth(case):
    cap = case["cap"]
    values = case["cents"]
    total = sum(values)
    breach = next((i for i, value in enumerate(accumulate(values), 1) if value > cap), None)
    signals = 0
    for day, shown in snapshots(case):
        if breach and day <= breach - 4 and len(shown) >= 7 and len(shown) == day:
            signals += sum(shown) * len(values) * 10 >= cap * len(shown) * 11
    material = 10 * total >= 11 * cap
    return dict(id=case["id"], total=total, breach=breach, material=material,
                observable=material and signals >= 3)


def write(name, rows):
    Path(name + ".jsonl").write_bytes(b"".join(
        (json.dumps(item, sort_keys=True) + "\n").encode() for item in rows
    ))


if __name__ == "__main__":
    for split, seed, year in [("validation", 19283232, 2027), ("holdout", 91017882, 2028)]:
        cases = sorted((case(seed, i, family, date(year, 1, 1))
                        for i in range(48) for family in FAMILIES), key=lambda x: x["id"])
        write(split, cases)
        write(split + ".truth", map(truth, cases))
