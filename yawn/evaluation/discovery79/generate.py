"""Synthetic USD ledgers. Integer cents, minutes since UTC cycle open."""
import calendar
import json
from datetime import date, timedelta
from itertools import accumulate
from pathlib import Path
from random import Random

DAY = 1440
FAMILIES = """
stable rollout departments agents sprint batch weekdays deadline quiet shutdown price
pool credits independent hard_limit configured delayed correction duplicate missing
twin_flat twin_shock cap_exact threshold_exact
""".split()


def cycle(year, family, index):
    # Twins share every input before the last charge.
    key = "twin" if family.startswith("twin") else family
    r = Random(f"switchyard-{year}-{key}-{index}")
    start = date(year, r.randint(1, 12), 1)
    days = calendar.monthrange(year, start.month)[1]
    cap = r.randrange(100, 10001) * 1000
    threshold = r.choice([80, 90, 95])
    hours = r.choice([0, 1, 6, 12, 24, 48, 72, 120, 168, 240, 336])
    profile = r.choice(["project", "organization", "department", "subscription"])
    feed = r.choice(["daily"] * 5 + ["weekly", "late", "outage"])
    if family in ("duplicate", "correction", "missing"):
        feed = family
    if family == "delayed":
        feed = "late"
    pivot = r.randint(6, days - 7)
    pace = r.randint(47, 153)
    demand, occurrence, publication = [], [], []
    for i in range(days):
        week = (start + timedelta(days=i)).weekday()
        weight = {
            "rollout": 35 + i * 6,
            "departments": 45 + 38 * (i // 7),
            "agents": 48 if i < pivot else 263,
            "sprint": 312 if pivot <= i < pivot + 5 else 54,
            "batch": 1650 if i == pivot else 56,
            "weekdays": 142 if week < 5 else 11,
            "deadline": 410 if i >= days - 4 else 63,
            "quiet": 0 if i % 4 else 344,
            "shutdown": 182 if i < pivot else 0,
            "price": 82 if i < pivot else 152,
            "pool": 73 + (97 if week in (1, 2, 3) else 0),
            "credits": 0 if i < pivot else 219,
            "independent": 31 if index % 2 else 180,
            "hard_limit": 160,
            "twin": 62,
        }.get(key, 100)
        noise = r.randint(94, 106) if key == "stable" else r.randint(69, 131)
        demand.append(cap * weight * (100 if key == "twin" else pace) * noise // (days * 10**6))
        occurrence.append(i * DAY + r.randint(1, DAY - 1))
        lag = dict(weekly=6-i % 7, late=3, outage=6 if i == pivot else 0,
                   missing=days if i == 0 else 0).get(feed, 0)
        publication.append((i + 1 + lag) * DAY + r.randint(20, 100))
    if family == "twin_shock":
        demand[-1] += cap
    if family in ("cap_exact", "threshold_exact"):
        total = cap if family == "cap_exact" else cap * threshold // 100
        demand = [total // days] * days
        demand[-1] += total - sum(demand)
    ledger = demand.copy()
    if family == "hard_limit":
        left = cap
        for i, value in enumerate(demand):
            ledger[i] = min(value, left)
            left -= ledger[i]
    adjustment = cap // 3 if index % 2 else -ledger[pivot]
    case = dict(id=f"{year}-{family}-{index}", start=str(start), family=family, feed=feed,
                profile=profile, cap=cap, threshold=threshold, hours=hours, ledger=ledger,
                occurrence=occurrence, publication=publication, delivery=r.choice([5, 60, 360]),
                pivot=pivot, adjustment=adjustment if feed == "correction" else 0)
    crossing = next((t for t, amount in zip(occurrence, accumulate(ledger)) if amount > cap), None)
    truth = dict(id=case["id"], total=sum(ledger), crossing=crossing, blocked=sum(demand)-sum(ledger))
    return case, truth


def snapshots(case):
    size = len(case["ledger"])
    for day in range(1, size + 2):
        now = day * DAY + 240
        n = next((i for i, t in enumerate(case["publication"]) if t + 20 > now), size)
        shown = case["ledger"][:n]
        p = case["pivot"]
        if p < n and day <= p + 3:
            shown[p] += case["adjustment"]
        yield now, shown
        if case["feed"] == "duplicate" and day % 3 == 0:
            yield now, shown.copy()
        if n == size:
            break


if __name__ == "__main__":
    for name, year, count in [("validation", 2029, 16), ("holdout", 2030, 80)]:
        pairs = [cycle(year, f, i) for f in FAMILIES for i in range(count)]
        for suffix, data in zip(["", ".truth"], zip(*pairs)):
            Path(name + suffix + ".jsonl").write_text(
                "".join(json.dumps(row, sort_keys=True) + "\n" for row in data))
