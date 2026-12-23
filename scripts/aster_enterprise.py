"""Rebuild fictional Aster Studio enterprise v1 exports. No application imports."""
import csv
from datetime import date, timedelta
from decimal import Decimal
from io import StringIO
from itertools import accumulate
from pathlib import Path
from random import Random

from benchmark.workbook import workbook

DIRECTORY = Path(__file__).resolve().parents[1] / "examples/enterprise-v1"
# Daily weights from Sunday through Saturday. South's Tuesdays are specified separately.
WEIGHTS = {
    "South": (58, 97, 0, 101, 95, 89, 62),
    "North": (70, 105, 108, 104, 102, 97, 74),
    "Harbor": (90, 100, 101, 100, 104, 99, 94),
}
# Provider balances and South Tuesday charges in whole USD, in source order.
PERIODS = (
    ("previous.csv", (122000, 76000, 50000), (5700, 6100, 5200, 6400)),
    ("current.xlsx", (200000, 67000, 45000), (12200, 15600, 23200, 15400)),
    ("next.csv", (177000, 68000, 46000), (10800, 11900, 12200, 11500)),
)


def daily(provider, balance, tuesdays, start):
    rng = Random(f"aster-v1/{provider}/{start}")
    weights = [w * rng.randint(94, 106) for w in WEIGHTS[provider] * 4]
    fixed = {2 + 7 * i: value for i, value in enumerate(tuesdays)} if provider == "South" else {}
    remaining = 100 * (balance - sum(fixed.values()))
    total_weight = sum(weights)
    allocated = 0
    for i, weight in enumerate(accumulate(weights)):
        target = remaining * weight // total_weight
        yield Decimal(target - allocated + 100 * fixed.get(i, 0)).scaleb(-2)
        allocated = target


def exports():
    for period, (name, balances, tuesdays) in enumerate(PERIODS):
        start = date(2026, 2, 1) + timedelta(weeks=4 * period)
        amounts = [daily(provider, balance, tuesdays, start)
                   for provider, balance in zip(WEIGHTS, balances, strict=True)]
        rows = [("date", "provider", "amount", "currency")]
        for i, values in enumerate(zip(*amounts, strict=True)):
            day = (start + timedelta(days=i)).isoformat()
            rows.extend((day, provider, value, "USD") for provider, value in zip(WEIGHTS, values))
        rows.append(("", "Total", Decimal(f"{sum(balances)}.00"), "USD"))
        if name.endswith(".xlsx"):
            yield name, workbook({"Charges": rows})
        else:
            out = StringIO()
            csv.writer(out, lineterminator="\n").writerows(rows)
            yield name, out.getvalue().encode()


if __name__ == "__main__":
    for filename, data in exports():
        (DIRECTORY / filename).write_bytes(data)
