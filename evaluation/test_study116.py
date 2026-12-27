import csv
from collections import Counter
from datetime import date
from decimal import Decimal
from io import StringIO
import json
import unittest

from evaluation.study116.design import INVOICES, ORDER, ROOT, invoice, keys


class StudyControls(unittest.TestCase):
    def test_counterbalance(self):
        arms = [slot.split() for slot in ORDER]
        expected = Counter(m+f for m in "SY" for f in "ABCD")
        for position in zip(*arms):
            self.assertEqual(Counter(position), expected)
        for a, b in arms:
            self.assertNotEqual(a[0], b[0])
            self.assertNotEqual(a[1], b[1])
            self.assertLess(INVOICES[a[1]][-1]*INVOICES[b[1]][-1], 0)

    def test_original_controls_and_peak(self):
        result = keys(date(2026, 12, 24))
        for form in result.values():
            a = form["aster"]
            rows = a.pop("pairs")
            self.assertEqual(max(rows, key=lambda row: Decimal(row[-1]))[0], a["peakRow"])
            self.assertEqual(sum(Decimal(row[-1]) for row in rows), Decimal(a["changes"][0]["matched"]))
        self.assertEqual(result, json.loads((ROOT / "evaluation/workbook82/controls.json").read_text()))

    def test_invoice_locks(self):
        for form, (pretax, tax, total, gap) in INVOICES.items():
            files = invoice(form)
            rows = list(csv.DictReader(StringIO(files["cost.csv"].decode())))
            self.assertEqual(len({row["lineItem/UsageStartDate"] for row in rows}), 30)
            self.assertEqual(pretax-sum(Decimal(row["lineItem/UnblendedCost"]) for row in rows), gap)
            self.assertEqual(pretax*Decimal(".08"), tax)
            self.assertEqual(pretax+tax, total)
            base = json.loads(files["invoice.json"])["InvoiceSummaries"][0]["BaseCurrencyAmount"]
            self.assertEqual(Decimal(base["TotalAmount"]), total)
