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

    def test_matched_rows_are_opt_in_and_follow_chronology(self):
        first, second = load("aster.csv"), load("aster.xlsx")
        result = review(second, first, include_match=True)
        pair = result.pop("match")
        self.assertEqual(result, review(first, second))
        self.assertEqual(pair["change"], "+89.75")
        self.assertEqual([(r["number"], r["date"], r["provider"], r["amount"]) for r in pair["rows"]],
                         [(3, "2026-01-27", "South", "100.00"), (3, "2026-02-03", "South", "189.75")])
        split = (DIRECTORY / "aster.csv").read_bytes().replace(
            b"2026-01-27,South,100.00,USD", b"2026-01-27,South,40.00,USD\n2026-01-27,South,60.00,USD")
        # A day with two source rows must never be presented as one charge.
        self.assertEqual(review(parse(split, "csv"), second, include_match=True), result)

    def test_summary_format_never_rounds_or_replaces_absence(self):
        from .templatetags.ledger import amount

        for raw, expected in (("Absent", "Absent"), ("0.00", "0.00"), ("+78000.00", "+78,000"),
                              ("-999999999999999.000000000001", "-999,999,999,999,999.000000000001"),
                              ("0.001", "0.001"), ("1000.10", "1,000.10")):
            self.assertEqual(amount(raw), expected)
