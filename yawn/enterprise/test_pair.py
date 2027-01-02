"""Azure controls must agree on identity before comparing money."""
from io import BytesIO
from unittest import TestCase

from evaluation.files97.verify import pack
from . import azure_invoice, delivery, full_bill, full_history, month_story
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
                    with self.assertRaisesRegex(ValueError, "2025-03-12"):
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

    def test_quantity_is_evidence_never_a_new_charge(self):
        from evaluation.pair99.measured import example
        from evaluation.review98.cedar import documents
        files = example()
        old = self.read(documents("march"))
        report = self.read(files)
        self.assertEqual(report["measured_rows"], 31)
        self.assertEqual(report["fingerprint"], old["fingerprint"])
        self.assertEqual(report["total"], "139500")
        self.assertEqual(full_history.compare_invoice(report, report["control"]), "0")
        with self.assertRaisesRegex(ValueError, "already saved"):
            full_history.replacement(old, report)
        page = full_history.page_rows(report["pages"][0])
        self.assertEqual(page[0][6], ["400000", "1K Tokens", "0.01"])
        for rate in (b"0.010000000001", b"0", b"NaN"):
            with self.subTest(rate=rate), self.assertRaises(ValueError):
                self.read({**files, "measured.csv": files["measured.csv"].replace(b",0.01", b","+rate, 1)})
        for field in (b"1K Tokens", b"0.01", b"400000"):
            costs = files["measured.csv"].replace(b","+field, b",")
            self.assertEqual(self.read({"cost.csv": costs})["measured_rows"], 0)

    def test_single_service_cannot_bypass_price_control(self):
        head, *rows = (ROOT/"multi95/example/azure.csv").read_bytes().splitlines()
        header = head + b",Quantity,EffectivePrice,UnitOfMeasure"
        measured = [r + b",1," + r.split(b",")[-1] + b",1K Tokens" for r in rows]
        raw = b"\n".join([header, *measured])
        self.assertEqual(azure_invoice.read_cost(raw)["cost"], "180000")
        with self.assertRaisesRegex(ValueError, "Row 2 .*effective price"):
            azure_invoice.read_cost(raw.replace(b",1,5500,", b",2,5500,", 1))
