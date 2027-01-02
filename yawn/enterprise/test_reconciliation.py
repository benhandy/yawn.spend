"""Verify the components independently of any monthly planning activity."""
from decimal import Decimal
from random import Random
from types import SimpleNamespace
from unittest import TestCase

from evaluation.enterprise_finance import corpus, reference
from evaluation.files97.verify import pack
from . import azure_invoice, full_bill, full_history
from .test_full import AZ, URL, post, preview, save
from .test_ops import Rehearsal


class Reconciliation(TestCase):
    def test_gross_gap_conservation(self):
        data = corpus.azure("Mosaic", 5, 186)
        sums = reference.totals(data)[0]
        report = full_bill.read(data)
        amounts = [-1, 0, 1, 60_000, -30_000]
        random = Random(1927)
        for delta in amounts + [random.randrange(-1_000, 25_000) for _ in range(100)]:
            before = int(sums["total"] * 100) + delta
            raw = corpus.azure_invoice("Mosaic", 5, before)
            doc = azure_invoice.invoice(azure_invoice.decode(raw), raw)
            result = full_history.reconciliation(report, doc)
            residual, tax, gross = (Decimal(result[k]) for k in ("residual", "tax", "including_tax"))
            self.assertEqual(residual, Decimal(delta) / 100)
            self.assertEqual(tax, Decimal((before * 8 + 50) // 100) / 100)
            self.assertEqual(gross, residual + tax)
            self.assertEqual(gross + sums["total"], Decimal(doc["total"]))

    def test_historical_summary_does_not_gain_new_calculation_text(self):
        data = corpus.azure("Juniper", 6, 180)
        report = full_bill.read(data)
        raw = corpus.azure_invoice("Juniper", 6, 40_000)
        doc = azure_invoice.invoice(azure_invoice.decode(raw), raw)
        row = SimpleNamespace(summary=report, invoice=doc, pk=4, revision=7)
        old = full_history.brief(row, None)
        self.assertNotIn("Explained by invoice tax", old)
        report["reconciliation_version"] = 1
        self.assertIn("Explained by invoice tax", full_history.brief(row, None))
        report.pop("reconciliation_version")
        self.assertEqual(full_history.brief(row, None), old)


class ReviewBreakdown(Rehearsal):
    def test_negative_penny_in_review_evidence_and_issue(self):
        client = self.signed_in(self.owner("Mosaic"))
        data = corpus.azure("Mosaic", 4, 180)
        before = int(reference.totals(data)[0]["total"] * 100) - 1
        raw = pack({"charges.csv.gz": data, "invoice.json": corpus.azure_invoice("Mosaic", 4, before)})
        proposed = preview(client, raw)
        self.assertContains(proposed, "Unexplained before tax</dt><dd>-0.01 USD")
        saved = post(client, proposed, "save", raw, confirm="yes")
        page = client.get(saved.url)
        self.assertContains(page, "Unexplained before tax</dt><dd>-0.01 USD")
        self.assertContains(client.get(saved.url+"&ref=invoice"), "Explained by invoice tax")
        issue = post(client, page, "issue")
        self.assertContains(client.get(issue.url+"?download=1"), "Unexplained before tax · -0.01 USD")
        self.assertFalse(client.get(URL).context["issue_ready"])

    def test_zero_net_postings_keep_both_sides(self):
        client = self.signed_in(self.owner("Juniper"))
        raw = AZ.replace(b"Usage,USD,OnDemand,5500", b"Refund,USD,OnDemand,-40", 1)
        raw = raw.replace(b"Usage,USD,OnDemand,5500", b"Purchase,USD,OnDemand,40", 1)
        page = preview(client, raw)
        self.assertContains(page, "Purchase</dt><dd>+40 USD")
        self.assertContains(page, "Refund</dt><dd>-40 USD")
        self.assertFalse(page.context["report"]["comparable"])
        saved = save(client, raw)
        document = post(client, client.get(saved.url), "export")
        self.assertContains(document, "Separate postings 2 · signed sum 0")
        self.assertContains(document, "Purchase · +40")
        self.assertContains(document, "Refund · -40")
        self.assertContains(document, "Usage excluding separate postings · 178000 USD")
