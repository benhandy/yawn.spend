"""Synthetic offline intake, source provenance and diagnostic reconciliation."""
import csv
from decimal import Decimal
from io import StringIO
from json import dumps
from unittest import TestCase

from browserdesk.test_engine import ROOT, review, source
from enterprise import azure_invoice, close_math, native_cost

AWS = ROOT / "evaluation/invoice94/example"
AZURE = ROOT / "evaluation/multi95/example"


def records(location, count):
    """Split a month into uniquely identified records of the same unit price."""
    output = StringIO(newline="")
    rows = list(csv.reader(StringIO(location.read_text())))
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(rows[0])
    for n in range(count):
        row = rows[n % 30 + 1].copy()
        if location.name == "azure.csv":
            row[7], row[-1] = f"Meter-X{n//30}", "50"
        else:
            row[0], row[10] = f"private-{n}", "1"
        writer.writerow(row)
    return output.getvalue().encode()


class NativeIntake(TestCase):
    def test_disjoint_equal_lines_keep_identity_and_exact_invoice(self):
        rows = (AWS / "cost.csv").read_text().splitlines()
        first = rows[1].replace("USD,8000", "USD,4000")
        rows[1:2] = [first.replace("04-02T00", "04-01T12"),
                     first.replace("line1,", "private-line,").replace("Usage,2025-04-01T00", "Usage,2025-04-01T12")]
        item = review(source("\n".join(rows)), invoice=source((AWS / "invoice.json").read_bytes(), "json"))
        self.assertTrue(item["ok"], item.get("error"))
        self.assertEqual(item["invoice"]["delta"], "2400")
        bill = item["bills"][0]
        self.assertEqual(len(bill["rows"]), 31)
        self.assertEqual([(r["number"], r["source"]) for r in bill["rows"][:2]],
                         [(2, "00:00:00–12:00:00 UTC"), (3, "12:00:00–24:00:00 UTC")])
        self.assertFalse(bill["overlaps"] or bill["intervalGaps"])
        for token in ("111111111111", "private-line", "9000000425"):
            self.assertNotIn(token, dumps(item))
        rows[2] = rows[2].replace("private-line", "line1")
        self.assertIn("row 3", review(source("\n".join(rows)))["error"])

    def test_limits_are_explicit_and_generic_ambiguity_stays_blocked(self):
        for count in (500, 501, 720, 4096):
            raw = records(AWS / "cost.csv", count)
            result = review(source(raw))
            self.assertTrue(result["ok"], result.get("error"))
            bill = result["bills"][0]
            self.assertEqual(len(bill["rows"]), count)
            self.assertEqual(bill["overlaps"], count - 30)
            self.assertEqual(Decimal(bill["total"]), count)
        with self.assertRaises(ValueError):
            native_cost.project(raw)
        self.assertIn("4096", review(source(records(AWS / "cost.csv", 4097)))["error"])
        error = review(source("date,provider,amount,currency\n" + "2025-01-01,East,10,USD\n"*2))["error"]
        self.assertNotIn("combine", error)

    def test_mixed_revisions_and_ineligible_aws_controls(self):
        text = (AWS / "cost.csv").read_text()
        header, *rows = text.splitlines()
        current = [header + ",x-ReportVersion"] + [r + ",v1" for r in rows]
        self.assertTrue(review(source("\n".join(current)))["ok"])
        for version in ("v2", ""):
            mixed = current + ["next-" + r + "," + version for r in rows]
            self.assertIn("Mixed report versions", review(source("\n".join(mixed)))["error"])
        for raw in (text.replace(",AWS,", ",MARKETPLACE,"), text.replace("9000000425", "  "),
                    text.replace("Amazon Web Services, Inc.", "unknown")):
            self.assertFalse(review(source(raw))["bills"][0]["invoiceEligible"])

    def test_independent_azure_meters_and_missing_or_duplicate_meter(self):
        raw = records(AZURE / "azure.csv", 3600)
        with self.assertRaises(ValueError):
            azure_invoice.read_cost(raw)
        result = review(source(raw), invoice=source((AZURE / "azure.json").read_bytes(), "json"))
        self.assertTrue(result["ok"], result.get("error"))
        self.assertEqual(result["invoice"]["delta"], "9000")
        self.assertEqual(result["bills"][0]["rows"][30]["source"], "Meter 2")
        self.assertNotIn("Meter-X", dumps(result))
        self.assertIn("Missing a meter", review(source(records(AZURE / "azure.csv", 59)))["error"])
        self.assertIn("Repeated day", review(source(raw.replace(b"Meter-X1,", b"Meter-X0,")))["error"])


def service(kind, *values):
    provider = "ALL" if kind == "usage" else "Compute"
    rows = [close_math.HEADER]
    for n, value in enumerate(values, 1):
        rows.append(f"{kind},ref-{kind},private-org,group,2025-04-01,2025-04-02,USD,service,"
                    f"2025-04-0{n},{provider},private-line{n},{value}")
    return "\n".join(rows)


class ServiceDetail(TestCase):
    def test_zero_net_keeps_both_exceptions_after_review(self):
        pair = [source(service("statement", 42600, 47400)), source(service("usage", 45000, 45000))]
        preview = review(*pair, dailyPair=True)
        self.assertTrue(preview["needsScope"])
        self.assertNotIn("changes", preview["detail"])
        result = review(*pair, dailyPair=True, sameScope=True)
        detail = result["detail"]
        self.assertEqual((detail["delta"], detail["absolute"]), ("0", "4800"))
        self.assertEqual([(r["usage"], r["statement"], r["difference"]) for r in detail["changes"]],
                         [(2, "2", "-2400"), (3, "3", "+2400")])
        self.assertFalse(detail["statement"]["checked"] or result["budgetEligible"])
        self.assertNotIn("private-", dumps(result))
        self.assertFalse(review(*pair, dailyPair=True, sameScope=True, invoice={})["ok"])

    def test_rejects_mismatches_coverage_and_ambiguous_records(self):
        usage = source(service("usage", 10, 20))
        csv_text = service("statement", 10, 20)
        for other in (csv_text.replace("private-org", "different"), csv_text.replace("ref-statement", "ref-usage"),
                      service("statement", 10), csv_text.replace("private-line2", "private-line1")):
            self.assertFalse(review(usage, source(other), dailyPair=True, sameScope=True)["ok"])
