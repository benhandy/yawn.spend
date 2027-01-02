"""Run with python -m unittest discover -s evaluation. No database or network."""
import io
import json
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

from pilot.finance import Hold, parse, review
from pilot.report import render_brief

ROOT = Path(__file__).resolve().parent
BILLS = ROOT.parent / "examples" / "pilot"
PANEL = json.loads((ROOT / "panel.json").read_text(encoding="utf-8"))


def csv(text):
    return parse(text.encode("utf-8"), "csv")


def cents(amount):
    return Decimal(amount) * 100


class Acceptance(unittest.TestCase):
    def test_holds(self):
        for case, text in PANEL["hold_csv"].items():
            with self.subTest(case=case), self.assertRaises(Hold):
                csv(text)

    def test_unknown_scope(self):
        output = io.BytesIO()
        with ZipFile(BILLS / "aster.xlsx") as source, ZipFile(output, "w") as dest:
            for name in source.namelist():
                raw = source.read(name)
                if name == "xl/workbook.xml":
                    raw = raw.replace(b'name="Charges"', f'name="{PANEL["hold_sheet"]}"'.encode())
                dest.writestr(name, raw)
        with self.assertRaisesRegex(Hold, "worksheet scope"):
            parse(output.getvalue(), "xlsx")

    def test_incompatible_comparisons(self):
        first = csv(PANEL["reported_csv"])
        self.assertFalse(first["checked"])
        self.assertIsNone(first["control"])
        for text in PANEL["hold_comparison_csv"]:
            with self.subTest(text=text):
                other = csv(text)
                with self.assertRaises(Hold):
                    review(first, other)

    def test_absence(self):
        first = PANEL["reported_csv"]
        second = first.replace("01-01", "01-08").replace("Red", "Blue")
        result = review(csv(first), csv(second))
        for driver in result["drivers"]:
            self.assertIn("Absent", [driver["before"], driver["after"]])
        self.assertIn("aliases", result["next_step"])

    def test_two_cycles(self):
        for name in ("aster", "birch"):
            with self.subTest(name=name):
                expected = PANEL[name]
                bills = [parse((BILLS / f"{name}.{ext}").read_bytes(), ext)
                         for ext in ("csv", "xlsx")]
                self.assertEqual([p["checked"] for p in bills], [name == "aster", True])
                result = review(*bills)
                self.assertEqual(review(*reversed(bills)), result)
                self.assertEqual(cents(result["change"]), expected["net"])
                self.assertEqual({d["provider"]: cents(d["change"]) for d in result["drivers"]},
                                 expected["deltas"])
                for side, p in zip(("before", "after"), bills):
                    self.assertEqual(cents(p["total"]), expected[side])
                    self.assertEqual(sum(cents(r["amount"]) for r in p["rows"]), expected[side])
                brief = render_brief([SimpleNamespace(data=p, version=1) for p in bills], result)
                self.assertIn("payment status are unknown", brief)
                if name == "aster":
                    pair = [p["rows"][1] for p in bills]
                    for row in pair:
                        self.assertEqual(row["number"], 3)
                        self.assertEqual(row["provider"], "South")
                        self.assertEqual(date.fromisoformat(row["date"]).weekday(), 1)
                    self.assertEqual(cents(pair[1]["amount"]) - cents(pair[0]["amount"]),
                                     expected["south_tuesday"])
                    self.assertIn("+89.75", result["next_step"])
                elif expected["verified_savings"] is False:
                    self.assertIn("cannot establish cause or realized savings", brief)
                    self.assertNotRegex(result["finding"].lower(), r"sav(ed|ing)")
