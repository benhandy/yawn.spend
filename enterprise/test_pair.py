"""Azure controls must agree on identity before comparing money."""
from io import BytesIO
from unittest import TestCase

from evaluation.files97.verify import pack
from . import delivery, full_bill, full_history, month_story
from .test_full import AZ, ROOT

DOC = (ROOT/"multi95/example/azure.json").read_bytes()


class Identity(TestCase):
    def test_literal_billing_resource(self):
        other = DOC.replace(b"/Microsoft.Billing/", b"/MicrosoftXBilling/")
        with self.assertRaisesRegex(ValueError, "billing profile"):
            delivery.control(other, "Azure")

    def test_every_resource_provider(self):
        for provider in (b"Other.Storage", b"Microsoft.CognitiveServices/providers/Other.Storage", b""):
            raw = AZ.replace(b"Microsoft.CognitiveServices", provider)
            with self.subTest(provider=provider):
                with self.assertRaisesRegex(ValueError, "provider"):
                    full_bill.stream(BytesIO(pack({"cost.csv": raw, "invoice.json": DOC})), local=True)
                with self.assertRaisesRegex(ValueError, "provider"):
                    full_history.compare_invoice(full_bill.read(raw), delivery.control(DOC, "Azure"))
                with self.assertRaisesRegex(ValueError, "provider"):
                    month_story.findings(full_bill.read(raw), None, None)


class Selection(TestCase):
    def read(self, files):
        return full_bill.stream(BytesIO(pack(files)), local=True)

    def test_frozen_panel_and_deliberate_recovery(self):
        import json
        from evaluation.pair99.fixtures import cases
        expected = json.loads((ROOT/"pair99/expected.json").read_text())
        for name, files in cases():
            decision = expected.pop(name)
            with self.subTest(case=name):
                if name == "missing_day":
                    self.assertEqual(decision, "report_only")
                    with self.assertRaisesRegex(ValueError, "days 12"):
                        self.read(files)
                    # Do not silently remove an invoice, even for an equal amount.
                    report = self.read({"month.csv": files["month.csv"]})
                    self.assertEqual(report["total"], "139500")
                    self.assertFalse(report["comparable"])
                    self.assertNotIn("control", report)
                elif decision == "invalid_selection":
                    with self.assertRaises(ValueError):
                        self.read(files)
                else:
                    report = self.read(files)
                    if decision == "report_only":
                        self.assertNotIn("control", report)
                    else:
                        diff = full_history.compare_invoice(report, report["control"])
                        self.assertEqual(diff, {"agreement": "0", "comparable_disagreement": "7240"}[decision])
        self.assertFalse(expected)

    def test_specific_repairs(self):
        with self.assertRaisesRegex(ValueError, "without costs"):
            full_bill.stream(BytesIO(DOC), "invoice.json", local=True)
        with self.assertRaisesRegex(ValueError, "billing account, billing profile"):
            self.read({"bill.csv": AZ, "invoice.json": DOC.replace(b"CEDAR-427", b"CEDAR-428")
                       .replace(b"BP-444", b"BP-445")})
        with self.assertRaisesRegex(ValueError, "invoiceid"):
            self.read({"bill.csv": AZ.replace(b"invoiceId", b"absent")})
        with self.assertRaisesRegex(ValueError, "same name"):
            self.read({"bill.csv": AZ, "BILL.CSV": AZ})
