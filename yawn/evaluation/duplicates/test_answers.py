"""Independent source controls followed by comparison with the existing reader."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).parent
KEY = json.loads((ROOT / "panel.json").read_text())


def cents(value):
    units, fraction = value.lstrip("+-").split(".")
    if len(fraction) != 2:
        raise ValueError("This fixture contract requires integer cents")
    return (-1 if value.startswith("-") else 1) * (100 * int(units) + int(fraction))


def rows(name):
    return list(csv.reader((ROOT / name).read_text().splitlines()))


class Duplicates(unittest.TestCase):
    def test_seal(self):
        seal = ROOT / "SHA256SUMS"
        self.assertEqual(sha256(seal.read_bytes()).hexdigest(),
                         "2545085a8fcbd931a9a4567929ed8e716924171292b671922820159229a913d3")
        for line in seal.read_text().splitlines():
            digest, name = line.split()
            self.assertEqual(sha256((ROOT / name).read_bytes()).hexdigest(), digest, name)

    def test_independent_posting_controls(self):
        raw = rows(KEY["held"])
        for line in KEY["held_rows"]:
            self.assertEqual(raw[line - 1], ["2025-01-05", "Pine", "12.25", "USD"])
        baseline = rows(KEY["baseline"])
        self.assertEqual(sum(cents(r[2]) for r in baseline[1:-1]), KEY["before_cents"])
        self.assertEqual(cents(baseline[-1][2]), KEY["before_cents"])
        for case in KEY["cases"]:
            with self.subTest(case=case["id"]):
                if case["posting_ids"] is None:
                    for field in ("replacement", "after_cents", "change_cents"):
                        self.assertIsNone(case[field])
                    continue
                pine = 1225 * len(set(case["posting_ids"]))
                expected = 2 * 1000 + pine
                bill = rows(case["replacement"])
                self.assertEqual([bill[1], bill[3]], [raw[1], raw[4]])
                self.assertEqual(cents(bill[2][2]), pine)
                self.assertEqual(cents(bill[-1][2]), expected)
                self.assertEqual(expected, case["after_cents"])
                self.assertEqual(expected - 4000, case["change_cents"])
        wrong = rows(KEY["conflicting_control"])
        self.assertEqual(wrong[:-1], rows("consolidated.csv")[:-1])
        self.assertEqual(cents(wrong[-1][2]), 4451)

    def test_reader_and_signed_change(self):
        from pilot.finance import Hold, parse, review

        def read(name):
            return parse((ROOT / name).read_bytes(), "csv")

        for key in ("held", "conflicting_control"):
            with self.assertRaises(Hold):
                read(KEY[key])
        baseline = read(KEY["baseline"])
        for case in KEY["cases"]:
            if case["replacement"]:
                bill = read(case["replacement"])
                self.assertTrue(bill["checked"])
                self.assertEqual(cents(bill["total"]), case["after_cents"])
                result = review(baseline, bill)
                self.assertEqual(cents(result["change"]), case["change_cents"])
                self.assertEqual(result["drivers"][0]["provider"], "Pine")
                self.assertEqual(cents(result["drivers"][0]["change"]), case["change_cents"])
