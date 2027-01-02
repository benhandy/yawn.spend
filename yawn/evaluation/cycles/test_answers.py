"""Score fixed synthetic cycles against hand-calculated totals and source rows."""
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import unittest

from pilot.finance import Hold, parse, review

ROOT = Path(__file__).parent
PANEL = json.loads((ROOT / "panel.json").read_text())


def cents(text):
    return Decimal(text) * 100


class TwoCycles(unittest.TestCase):
    def test_seal(self):
        self.assertEqual(sha256((ROOT / "panel.json").read_bytes()).hexdigest(),
                         "443f6fabe215fce7f76445d92d053056d338c805ac2020ecc24de13a283aafd1")
        for line in (ROOT / "SHA256SUMS").read_text().splitlines():
            digest, name = line.split()
            self.assertEqual(sha256((ROOT / name).read_bytes()).hexdigest(), digest, name)

    def test_controlled_pairs(self):
        for case in PANEL:
            with self.subTest(case=case["id"]):
                bills, charges = [], []
                for period, total, row in (("first", "before", "row1"), ("second", "after", "row2")):
                    source = ROOT / case[period]
                    rows = list(csv.reader(source.read_text().splitlines()))
                    amounts = [cents(r[2]) for r in rows[1:] if r[0]]
                    self.assertEqual(sum(amounts), case[total])
                    bill = parse(source.read_bytes(), "csv")
                    self.assertEqual(cents(bill["total"]), case[total])
                    self.assertEqual(bill["currency"], case["currency"])
                    self.assertEqual(bill["checked"], rows[-1][1] == "Total")
                    bills.append(bill)
                    if case["eligible"]:
                        ref = case[row]
                        raw = rows[ref - 1]
                        self.assertEqual(raw[1], case["provider"])
                        self.assertTrue(raw[0].endswith("-12"))
                        evidence = next(r for r in bill["rows"] if r["number"] == ref)
                        self.assertEqual((evidence["date"], evidence["provider"], evidence["amount"]),
                                         tuple(raw[:3]))
                        charges.append(cents(raw[2]))
                if not case["eligible"]:
                    with self.assertRaises(Hold):
                        review(*bills)
                    continue
                self.assertEqual(charges[1] - charges[0], case["delta"])
                net = case["after"] - case["before"]
                for pair in (bills, bills[::-1]):
                    result = review(*pair)
                    self.assertEqual(cents(result["change"]), net)
                    first, other = result["drivers"]
                    self.assertEqual(first["provider"], case["provider"])
                    self.assertEqual(cents(first["change"]), case["delta"])
                    self.assertEqual(cents(other["change"]), net - case["delta"])
                    self.assertNotIn("savings", result["finding"].lower())

    def test_correctable_holds(self):
        for case in PANEL:
            if case["hold"]:
                with self.subTest(case=case["id"]), self.assertRaises(Hold):
                    parse((ROOT / case["hold"]).read_bytes(), "csv")
