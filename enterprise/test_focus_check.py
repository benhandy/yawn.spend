"""Projection checks for offsets, tax, independent identity and incomplete evidence."""
from unittest import TestCase

from evaluation.enterprise_finance.focus_lines import sample
from . import focus_check, parser


class InvoiceDetail(TestCase):
    def test_invoice_tax_and_signed_postings(self):
        costs, detail = sample()
        real = parser._child(len(costs).to_bytes(4, "big") + costs + detail, "focus-detail")
        self.assertEqual(real, focus_check.compare(costs, detail))
        self.assertEqual(real["recorded"], "31769.990000000031")
        self.assertEqual(real["gross"], "31869.990000000031")
        self.assertEqual(real["invoice_categories"]["Credit"], "-100")
        self.assertEqual(real["invoice_categories"]["Adjustment"], "-0.01")
        self.assertEqual(real["tax_rows"], [7])
        self.assertEqual(real["comparisons"][0]["source_rows"], list(range(2, 33)))
        self.assertEqual(real["mismatched_lines"], 0)
        self.assertNotIn("Sample Supplier", str(real))

    def test_no_offsetting_errors_even_below_a_cent(self):
        from decimal import Decimal
        for shift in (125, -50, Decimal("0.000000000001")):
            result = focus_check.compare(*sample(shift))
            self.assertEqual(result["residual"], "0")
            self.assertEqual(result["mismatched_lines"], 2)
            self.assertEqual(result["arithmetic"], "unexplained_lines")
            self.assertEqual([Decimal(row["residual"]) for row in result["comparisons"][:2]], [shift, -shift])

    def test_scope_tax_and_duplicate_controls(self):
        costs, detail = sample()
        for old, new in ((b"Issued", b"Voided"), (b"Issued", b"Open"), (b"L-0", b"L-1"),
                         (b"USD", b"EUR"), (b"B-101", b"B-102"), (b"INV-202501", b"INV-202502"),
                         (b"Tax", b"Usage"), (b"USD,100,", b"USD,101,")):
            altered = detail.replace(old, new, 1)
            self.assertNotEqual(detail, altered)
            with self.subTest(field=old), self.assertRaises(ValueError):
                focus_check.compare(costs, altered)
        overlap = costs.replace(b"2025-01-02T00:00:00Z", b"2025-01-02T01:00:00Z", 1)
        with self.assertRaisesRegex(ValueError, "overlapping"):
            focus_check.compare(overlap, detail)
        for broken in (costs + costs.splitlines(True)[1], costs.replace(b"-100", b"100"),
                       costs.replace(b"L-0", b"L-6"), costs.replace(b"L-0", b"L-5"),
                       costs[:-80], costs.replace(b"2025-01-01", b"2024-12-31"),
                       costs.replace(b"ChargeClass", b"BilledCost"), costs.replace(b"R-0,", b"R-0,Correction")):
            with self.assertRaises(ValueError):
                focus_check.compare(broken, detail)
        with self.assertRaisesRegex(ValueError, "explicit tax"):
            focus_check.compare(costs, b"".join(detail.splitlines(True)[:-1]))
        with self.assertRaisesRegex(ValueError, "no corresponding"):
            focus_check.compare(b"".join(costs.splitlines(True)[:-1]), detail)


class IntakeGuidance(TestCase):
    def test_specific_holds_do_not_interpret_unknown_bases(self):
        import io
        from .full_bill import stream
        for name, raw, why in [
                ("part.parquet", b"PAR1", "Parquet"),
                ("cost.xlsx", b"PK", "workbook"),
                ("cost.csv", sample()[0], "FOCUS"),
                ("cost.json", b'{"data":[],"has_more":false}', "OpenAI or Claude"),
                ("billing.csv", b"billing_account_id,cost_type,cost,currency\n", "Google Cloud")]:
            with self.subTest(file=name), self.assertRaisesRegex(ValueError, why):
                stream(io.BytesIO(raw), name, local=True)
