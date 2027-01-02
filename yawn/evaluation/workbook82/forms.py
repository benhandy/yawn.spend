"""Produce equivalent fictional evidence and Decimal keys without importing the product."""
import csv
import json
import sys
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


BASE = Path(__file__).resolve().parents[2] / "examples/enterprise-v1/previous.csv"
WEEK = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
DAY = timedelta(days=1)
NAMES = ("South", "North", "Harbor")
# Changes per day in USD, weekday number, additional charge on that weekday,
# repeat changes, Cedar week 1 and 2 rates, repeated day, revised day and adjustment.
FORMS = {
    "A": ((1500, -100, -200), 0, 8000, (-1100, 100, 200), 4420, 8110, 6, 9, -900),
    "B": ((-300, -200, 1700), 2, 7000, (100, 100, -1150), 4610, 7960, 10, 12, 700),
    "C": ((-250, 1550, -200), 4, 7300, (200, -1250, 150), 4520, 8240, 8, 10, -1200),
    "D": ((1600, -200, -300), 3, 8100, (-1200, 200, 150), 4710, 7820, 11, 8, 1100),
}


def aster(peak, first, weekday, extra, repeat):
    with BASE.open(newline="") as stream:
        header, *rows, footer = csv.reader(stream)
    assert header == ["date", "provider", "amount", "currency"]
    assert footer == ["", "Total", "248000.00", "USD"] and len(rows) == 84
    lead = first.index(max(first))
    # Rotate the largest matched day, preserving the four-week sum.
    increments = [-300, 0, -200, -100]
    increments[peak] += 600
    books = [[], [], []]
    for index, (stamp, provider, raw, unit) in enumerate(rows):
        day = date.fromisoformat(stamp)
        pos = index % 3
        assert provider == NAMES[pos] and unit == "USD"
        current = Decimal(raw) + first[pos]
        if day.weekday() == weekday and pos == lead:
            current += extra + increments[index // 21]
        for i, value in enumerate([Decimal(raw), current, current + repeat[pos]]):
            assert value > 0
            books[i].append([str(day + i * 28 * DAY), provider, str(value), unit])
    totals = []
    for book in books:
        groups = Counter()
        for stamp, name, raw, _ in book:
            amount = Decimal(raw)
            groups[name] += amount
            groups["total"] += amount
            if name == NAMES[lead] and date.fromisoformat(stamp).weekday() == weekday:
                groups["matched"] += amount
        assert all(v == int(v) for k, v in groups.items() if k != "matched")
        totals.append({k: v for k, v in groups.items()})
        book.append(["", "Total", str(groups["total"]), "USD"])
    changes = [{k: b[k] - a[k] for k in a} for a, b in zip(totals, totals[1:])]
    assert changes[0]["total"] > 40000 and changes[1]["total"] < -20000
    key = dict(totals=totals, changes=changes, lead=NAMES[lead], weekday=WEEK[weekday],
               rows=[2 + 3 * ((weekday + 1) % 7) + lead + 21 * i for i in range(4)])
    key["peakRow"] = key["rows"][peak]
    return header, books, key


def cedar(as_of, early, late, duplicate, revised, change):
    start = as_of - 14 * DAY
    rows = [[str(start + i * DAY), "Cedar / compute", "USD", early if i < 7 else late]
            for i in range(14)]
    closed = [[str(start + (i-30) * DAY), "Cedar / compute", "USD", 5400] for i in range(30)]
    corrected = [row[:] for row in rows]
    corrected[revised-1][-1] += change
    files = [closed, rows[:12], rows, rows + [rows[duplicate-1]], corrected]
    keys = []
    for file in files:
        days = len(file)
        if len({r[0] for r in file}) != days:
            keys.append(dict(state="Hold", repeated=file[-1][0]))
            continue
        actual = sum(r[-1] for r in file)
        state = {12: "Stale", 30: "Closed", 14: "At risk"}[days]
        key = dict(actual=actual, remaining=180000-actual, state=state,
                   threshold="Reached" if actual >= 162000 else "Below", through=file[-1][0])
        if days == 14:
            for label, window in [("paceClose", 14), ("recentClose", 7)]:
                pace = Decimal(sum(r[-1] for r in file[-window:])) / window
                value = (actual + 16 * pace).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
                assert value > 180000
                key[label] = str(value)
        keys.append(key)
    return files, dict(files=keys, day=revised, revised=rows[revised-1][0],
                       before=late, after=late+change, change=change)


def prepare(today, dest=None):
    keys = {}
    for index, (name, args) in enumerate(FORMS.items()):
        header, books, a = aster(index, *args[:4])
        files, c = cedar(today, *args[4:])
        keys[name] = dict(aster=a, cedar=c)
        if dest:
            folder = dest / name
            folder.mkdir()
            native = dest / "native" / name
            native.mkdir(parents=True)
            (folder / "previous.csv").write_bytes(BASE.read_bytes())
            (dest / f"{name}.json").write_text(json.dumps(dict(books=books, files=files)))
            with (folder / "next.csv").open("w", newline="") as stream:
                csv.writer(stream).writerows([header, *books[-1]])
            for i, file in enumerate(files, 1):
                with (folder / f"cedar-{i}.csv").open("w", newline="") as stream:
                    csv.writer(stream).writerows([["date", "scope", "unit", "amount"], *file])
                info = c["files"][i-1]
                body = ("No reading supplied for this version." if info["state"] == "Hold" else
                        f"Recorded through {info['through']} UTC · USD {info['actual']:,}\n"
                        f"90% of USD 180,000 · {info['threshold']}")
                (native / f"cedar-{i}.txt").write_text(
                    f"Simulated native reference · Cedar / compute · {name} · file {i}\n{body}\n")
    keys = json.loads(json.dumps(keys, default=str))
    if dest:
        (dest / "keys.json").write_text(json.dumps(keys, indent=2) + "\n")
    return keys


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    if len(sys.argv) == 1:
        assert prepare(date(2026, 12, 24)) == json.loads(Path(__file__).with_name("controls.json").read_text())
        print("Four locked source controls passed")
    else:
        prepare(date.fromisoformat(sys.argv[2]), Path(sys.argv[1]))
