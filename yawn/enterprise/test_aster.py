"""Controls for the fictional enterprise walkthrough, independent of its generator."""
import csv
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from xml.etree import ElementTree
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1] / "examples/enterprise-v1"
FILES = ("previous.csv", "current.xlsx", "next.csv")
PROVIDERS = ("South", "North", "Harbor")
TOTALS = (248000, 312000, 291000)
BALANCES = ((122000, 76000, 50000), (200000, 67000, 45000), (177000, 68000, 46000))


def source(path):
    """Read only the committed fixture's inline strings and numeric cells."""
    if path.suffix == ".csv":
        with path.open(encoding="utf-8", newline="") as file:
            return list(csv.reader(file))
    with ZipFile(path) as archive:
        sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    rows = []
    for row in sheet.findall(".//{*}row"):
        cells = {cell.get("r"): "".join(cell.itertext()) for cell in row}
        rows.append([cells.get(f"{col}{len(rows) + 1}", "") for col in "ABCD"])
    return rows


class AsterStudio(TestCase):
    def test_independent_source_controls(self):
        south = []
        for i, name in enumerate(FILES):
            header, *rows, control = source(ROOT / name)
            self.assertEqual(header, ["date", "provider", "amount", "currency"])
            self.assertEqual(control, ["", "Total", f"{TOTALS[i]}.00", "USD"])
            self.assertEqual(len(rows), 84)
            balances = [Decimal(0)] * 3
            for j, (day, provider, value, unit) in enumerate(rows):
                expected = date(2026, 2, 1) + timedelta(days=28 * i + j // 3)
                self.assertEqual((day, provider, unit), (expected.isoformat(), PROVIDERS[j % 3], "USD"))
                balances[j % 3] += Decimal(value)
            self.assertEqual(tuple(balances), BALANCES[i])
            self.assertEqual(sum(balances), Decimal(control[2]))
            south.append({n: Decimal(row[2]) for n, row in enumerate(rows, 2) if row[1] == "South"})

        before, after, _ = south
        self.assertEqual([(before[n], after[n]) for n in (8, 29, 50, 71)],
                         [(5700, 12200), (6100, 15600), (5200, 23200), (6400, 15400)])
        changes = {n: after[n] - before[n] for n in before}
        self.assertEqual(sum(changes[n] for n in (8, 29, 50, 71)), 43000)
        self.assertEqual(sum(changes.values()), 78000)
        self.assertEqual(max((value, n) for n, value in changes.items()), (18000, 50))

    def test_rebuild(self):
        from scripts.aster_enterprise import exports
        self.assertEqual(dict(exports()), {name: (ROOT / name).read_bytes() for name in FILES})

    def test_application(self):
        from enterprise.parser import parse
        from pilot.finance import review
        from pilot.report import render_brief

        periods = [parse((ROOT / name).read_bytes(), name.split(".")[1]) for name in FILES]
        for period, name, total in zip(periods, FILES, TOTALS):
            self.assertTrue(period["checked"])
            self.assertEqual((period["currency"], period["control"], period["total"]),
                             ("USD", 86, f"{total}.00"))
            self.assertEqual(period["rows"], [
                dict(number=n, date=day, provider=provider, amount=amount)
                for n, (day, provider, amount, _) in enumerate(source(ROOT / name)[1:-1], 2)
            ])

        previous, current, following = periods
        result = review(previous, current)
        self.assertEqual(result["change"], "+64000.00")
        self.assertEqual(result["drivers"], [
            dict(provider=name, before=f"{before}.00", after=f"{after}.00", change=change)
            for name, before, after, change in zip(PROVIDERS, *BALANCES[:2],
                                                   ("+78000.00", "-9000.00", "-5000.00"))
        ])
        for detail in ("South", "2026-02-17", "2026-03-17", "+18000.00"):
            self.assertIn(detail, result["next_step"])
        brief = render_brief([SimpleNamespace(data=p, version=1) for p in periods[:2]], result)
        self.assertIn("Net change   USD +64000.00", brief)
        self.assertIn("122000.00 → 200000.00  (+78000.00)", brief)
        for i in (1, 2):
            self.assertIn(f"Export {i} · source rows " + ", ".join(map(str, range(2, 86, 3))), brief)
        repeat = review(current, following)
        self.assertEqual(repeat["change"], "-21000.00")
        self.assertEqual(repeat["drivers"][0]["provider"], "South")
        self.assertCountEqual([(d["provider"], d["change"]) for d in repeat["drivers"]],
                              [("South", "-23000.00"), ("North", "+1000.00"), ("Harbor", "+1000.00")])
