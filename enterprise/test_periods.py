"""Aster's third bill. Independent expectations in cents, in source row order."""
from decimal import Decimal
from itertools import combinations
from pathlib import Path
from unittest import TestCase

from pilot.finance import Hold, parse, review

DIRECTORY = Path(__file__).resolve().parents[1] / "examples/pilot"
BILLS = (
    ("aster.csv", 52200, (15000, 10000, 13015, 8060, 6125)),
    ("aster.xlsx", 60200, (14128, 18975, 12387, 7560, 7150)),
    ("aster-third.csv", 57000, (15028, 13975, 12387, 8460, 7150)),
)
PROVIDERS = ("North", "South", "North", "Harbor", "South")


def load(name):
    path = DIRECTORY / name
    return parse(path.read_bytes(), path.suffix[1:])


def cents(amount):
    return Decimal(amount) * 100


class RecurringBills(TestCase):
    def test_all_pairs_in_both_orders(self):
        bills = []
        for name, total, amounts in BILLS:
            data = load(name)
            self.assertEqual(sum(amounts), total)
            self.assertEqual(cents(data["total"]), total)
            self.assertTrue(data["checked"])
            self.assertEqual(data["control"], 7)
            self.assertEqual([(r["number"], r["provider"], cents(r["amount"])) for r in data["rows"]],
                             list(zip(range(2, 7), PROVIDERS, amounts)))
            bills.append(data)

        for a, b in combinations(range(3), 2):
            diff = [y - x for x, y in zip(BILLS[a][2], BILLS[b][2])]
            expected = {"North": diff[0] + diff[2], "South": diff[1] + diff[4], "Harbor": diff[3]}
            for i, j in [(a, b), (b, a)]:
                with self.subTest(first=i, second=j):
                    result = review(bills[i], bills[j])
                    self.assertEqual(cents(result["change"]), BILLS[b][1] - BILLS[a][1])
                    self.assertEqual({r["provider"]: cents(r["change"]) for r in result["drivers"]},
                                     expected)
                    self.assertEqual(result["drivers"][0]["provider"], "South")
                    self.assertNotIn("savings", result["finding"].lower())

    def test_third_period_control_is_binding(self):
        raw = (DIRECTORY / BILLS[2][0]).read_bytes()
        with self.assertRaises(Hold):
            parse(raw.replace(b"570.00", b"570.01"), "csv")
