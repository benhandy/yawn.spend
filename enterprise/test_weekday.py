from decimal import Decimal
from copy import deepcopy
from pathlib import Path

from django.test import SimpleTestCase

from pilot import finance
from . import weekday


class WeekdayProof(SimpleTestCase):
    def setUp(self):
        folder = Path(__file__).resolve().parents[1] / "examples/enterprise-v1"
        self.bills = [finance.parse((folder / name).read_bytes(), name.split(".")[1])
                      for name in ("previous.csv", "current.xlsx")]
        self.result = finance.review(*self.bills, include_match=True)

    def test_signed_subtotals_bind_row_numbers_and_omit_alias(self):
        rows = weekday.subtotals(self.bills, self.result)
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[1]["earlier"], "8, 29, 50, 71")
        self.assertEqual(rows[1]["day"], "Tuesday")
        rendered = weekday.brief(rows, "USD")
        self.assertNotIn("South", rendered)
        self.assertIn("rows 8, 29, 50, 71", rendered)
        self.assertEqual(sum(Decimal(r["change"]) for r in rows), 78000)

    def test_partial_or_ambiguous_references_stay_hidden(self):
        for field, value in (("checked", False), ("start", "2026-03-02"),
                             ("end", "2026-03-26"), ("currency", "EUR")):
            with self.subTest(field=field):
                altered = deepcopy(self.bills)
                altered[1][field] = value
                self.assertEqual(weekday.subtotals(altered, self.result), [])
        for change in ("missing", "duplicate", "shifted"):
            altered = deepcopy(self.bills)
            rows = altered[1]["rows"]
            if change == "duplicate":
                rows.append(rows[0])
            elif change == "missing":
                rows.pop(0)
            else:
                rows[0]["date"] = "2026-02-28"
            self.assertEqual(weekday.subtotals(altered, self.result), [])
        self.assertEqual(weekday.subtotals(self.bills, {}), [])
        self.assertEqual(weekday.brief([], "USD"), "")

    def test_frozen_return_panel(self):
        import hashlib
        import json

        root = Path(__file__).resolve().parents[1] / "evaluation/launch116/holdout"
        for item in (root / "frozen.sha256").read_text().splitlines():
            digest, name = item.split()
            self.assertEqual(hashlib.sha256((root / name).read_bytes()).hexdigest(), digest)
        for name, key in json.loads((root / "expected.json").read_text()).items():
            with self.subTest(name=name):
                bills = [finance.parse((root / name / file).read_bytes(), "csv")
                         for file in ("previous.csv", "current.csv")]
                result = finance.review(*bills, include_match=True)
                groups = weekday.subtotals(bills, result)
                self.assertEqual(len(groups), len(key["groups"]))
                if groups:
                    self.assertEqual(result["match"]["provider"], key["lead"])
                for group in groups:
                    expected = key["groups"][group["day"]]
                    for field in ("before", "after", "change"):
                        self.assertEqual(Decimal(group[field]), Decimal(expected[field]))
                    for field in ("earlier", "later"):
                        self.assertEqual(group[field], ", ".join(map(str, expected["rows"])))
