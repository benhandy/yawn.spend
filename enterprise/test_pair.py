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
