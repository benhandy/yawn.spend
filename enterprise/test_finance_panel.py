"""Cross-check all generated panels and held deliveries against a separate ledger."""
from decimal import Decimal
import io
from itertools import chain
from unittest import TestCase

from evaluation.enterprise_finance import panel
from evaluation.files97.verify import pack
from . import full_bill, full_history


class FinancePanel(TestCase):
    def test_three_month_controls_and_deliberate_mutations(self):
        disposition = dict(checked=0, reported=0, hold=0)
        original = None
        for name, files, outcome in chain(panel.scenarios(), panel.challenges()):
            with self.subTest(name=name):
                source = io.BytesIO(pack(files))
                if outcome == "hold":
                    with self.assertRaises(ValueError):
                        full_bill.stream(source, local=True)
                    disposition["hold"] += 1
                    continue
                expected = panel.expected(files, outcome)
                ledger = full_bill.stream(source, local=True)
                self.assertEqual(ledger["count"], expected["rows"])
                self.assertEqual(sum(g["count"] for g in ledger["groups"]), ledger["count"])
                self.assertEqual(sum(Decimal(g["amount"]) for g in ledger["groups"]), Decimal(ledger["total"]))
                for key in ("ai", "other", "unknown", "exception", "total"):
                    self.assertEqual(Decimal(ledger[key]), Decimal(expected["usd"][key]))
                if outcome == "reported":
                    self.assertFalse(ledger["comparable"])
                    self.assertNotIn("control", ledger)
                    if name == "missing-day":
                        self.assertEqual(ledger["missing_days"], [13])
                    if name == "postings":
                        self.assertEqual(ledger["exceptions"], 5)
                        postings = dict(full_history.reconciliation(ledger, None)["postings"])
                        self.assertEqual((postings["Purchase"], postings["Refund"]), ("+31.07", "-31.07"))
                    disposition["reported"] += 1
                    continue
                self.assertTrue(ledger["comparable"])
                doc = ledger["control"]
                for key, control in [("before", "before"), ("tax", "tax"), ("total", "gross")]:
                    self.assertEqual(Decimal(doc[key]), Decimal(expected["usd"][control]))
                self.assertEqual(Decimal(full_history.compare_invoice(ledger, doc)), Decimal(expected["usd"]["gap"]))
                if name == "Mosaic-4-MCA":
                    original = ledger
                if name == "Mosaic-4-MCA-reissued":
                    full_history.replacement(original, ledger)
                disposition["checked"] += 1
        self.assertEqual(disposition, dict(checked=13, reported=2, hold=8))
