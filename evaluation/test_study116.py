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


class ReleaseBoundaries(unittest.TestCase):
    def test_only_current_evidence_leaves_the_desk(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from evaluation.study116.build import envelopes
        from evaluation.workbook82.forms import prepare

        stages = {
            "start": {"previous.csv", "cedar-1.csv"},
            "close": {"current.xlsx"},
            "return": {"next.csv"},
            "budget": {"cedar-2.csv"},
            "update": {"cedar-3.csv"},
            "review": {"cedar-4.csv"},
            "reissue": {"cedar-5.csv"},
            "invoice": {"invoice.json", "cost.csv"},
            "check": set(),
        }
        with TemporaryDirectory() as tmp:
            packet = Path(tmp)
            prepare(date(2026, 12, 24), packet)
            for form in "ABCD":
                (packet / form / "current.xlsx").write_bytes(b"placeholder")
                (packet / form / "leaked-answer.txt").write_bytes(b"broken")
                sets = dict(envelopes(packet, form))
                self.assertEqual(sets.keys(), stages.keys())
                for label, payload in sets.items():
                    prompt = payload.pop("Read first.html").decode()
                    self.assertEqual(set(payload), stages[label])
                    self.assertNotRegex(prompt, r"(?i)<script|href=|src=|answer key|keys.json|facilitator")
                    for name in set.union(*stages.values()) - stages[label]:
                        self.assertNotIn(name, prompt)
                    for name, data in payload.items():
                        if label != "invoice":
                            self.assertEqual(data, (packet / form / name).read_bytes())

    def test_do_not_overwrite_a_session(self):
        from evaluation.study116.build import build
        with self.assertRaises(FileExistsError):
            build(None, ROOT, None)
