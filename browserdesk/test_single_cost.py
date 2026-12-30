"""Independent, fictional single-export controls. No cloud calls or floating-point arithmetic."""
import csv
from datetime import datetime, timedelta
from decimal import Decimal
import gzip
from io import StringIO
import json
from random import Random
from unittest import TestCase

from browserdesk.engine import dispatch
from browserdesk.test_engine import ROOT, review, source
from browserdesk.test_verified_intake import AWS, AZURE


def month(provider, count):
    """Construct an April export with the same cost every two lines, in varying splits."""
    if provider == "azure":
        layout = AZURE / "azure.csv"
    elif provider == "aws":
        layout = AWS / "cost.csv"
    else:
        layout = ROOT / "evaluation/native93/example/focus.csv"
    head, row, *_ = csv.reader(StringIO(layout.read_text()))
    if provider == "focus":
        head += ["ResourceId", "EffectiveCost"]
        row += ["", "1.00"]
    text = StringIO(newline="")
    export = csv.writer(text, lineterminator="\n")
    export.writerow(head)
    for i in range(count):
        day = datetime(2025, 4, 1) + timedelta(days=(i // 2) % 30)
        start = day.strftime("%Y-%m-%dT%H:%M:%SZ")
        end = (day + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        price = ("23.999", "24.001")[i % 2]
        if provider == "aws":
            row[0], row[7], row[8], row[10] = f"aws-id-{i}", start, end, price
        elif provider == "azure":
            row[5], row[7], row[13] = str(day.date()), f"meter-X{i//60}-{i%2}", "15"
        else:
            row[7], row[8], row[11], row[12] = start, end, price, f"asset-{i}"
        export.writerow(row)
    return text.getvalue().encode()


def decimal_total(raw, key):
    return sum(Decimal(r[key]) for r in csv.DictReader(StringIO(raw.decode())))


class SingleCost(TestCase):
    def test_recovery_advice_keeps_missing_coverage_and_private_values_separate(self):
        for data, advice in (
            ({"executionId": "private-run", "columns": [], "dataFiles": []}, "manifest"),
            ({"has_more": True, "next_page": "private-cursor", "data": []}, "another page"),
            ({"InvoiceSummaries": [{"InvoiceId": "private-code"}]}, "matching monthly cost CSV"),
        ):
            held = review(source(json.dumps(data), "json"))
            self.assertEqual(set(held), {"error", "ok"})
            self.assertIn(advice, held["error"])
            self.assertNotIn("private-", held["error"])

    def test_native_rows_total_control_and_tax(self):
        for provider, size, amount_key, amount, invoice, gap in (
            ("aws", 10000, "lineItem/UnblendedCost", 240000, AWS / "invoice.json", 2400),
            ("azure", 12000, "costInBillingCurrency", 180000, AZURE / "azure.json", 9000),
            ("focus", 10000, "BilledCost", 240000, None, None),
        ):
            with self.subTest(provider=provider):
                raw = month(provider, size)
                self.assertEqual(decimal_total(raw, amount_key), amount)
                self.assertGreater(len(raw), 1_000_000)
                file = source(raw)
                answer = review(file, singleNative=True, invoice=source(invoice.read_bytes(), "json") if invoice else None)
                self.assertTrue(answer["ok"], answer.get("error"))
                bill = answer["bills"][0]
                self.assertTrue(bill["large"])
                self.assertEqual(Decimal(bill["total"]), amount)
                self.assertEqual([row["number"] for row in bill["rows"]], list(range(2, size+2)))
                self.assertEqual(sum(Decimal(r["amount"]) for r in bill["rows"]), amount)
                if invoice:
                    check = answer["invoice"]
                    self.assertEqual(Decimal(check["delta"]), gap)
                    self.assertEqual(Decimal(check["before"]) + Decimal(check["tax"]), Decimal(check["total"]))
                else:
                    self.assertFalse(bill["invoiceEligible"])

    def test_last_line_and_overflow_hold(self):
        raw = month("aws", 12000)
        for invalid, reason in (
            (raw.replace(b"aws-id-11999,", b"aws-id-1,"), "12001"),
            (raw[:-2] + b'\xff\n', "UTF-8"),
            (raw + raw.splitlines(keepends=True)[1], "12000"),
            (raw + b"a"*65537, "65,536"),
            (raw.ljust(4_000_001), "4,000,000"),
            (month("azure", 11999), "Missing a meter"),
        ):
            with self.subTest(reason=reason):
                held = review(source(invalid), singleNative=True)
                self.assertEqual(set(held), {"ok", "error"})
                self.assertIn(reason, held["error"])

    def test_exact_byte_limit_retains_unmodified_descriptions(self):
        # An existing descriptive field must not change cost or count.
        raw = month("aws", 12000).splitlines()
        head = raw[0] + b",lineItem/LineItemDescription"
        body = [row + b",Metered compute " for row in raw[1:]]
        extra = 4_000_000 - len(b"\n".join([head, *body]))
        width, more = divmod(extra, len(body))
        data = b"\n".join([head, *(row + b"A"*(width + (n < more)) for n, row in enumerate(body))])
        self.assertEqual(len(data), 4_000_000)
        bill = review(source(data), singleNative=True)["bills"][0]
        self.assertEqual(len(bill["rows"]), 12000)
        self.assertEqual(Decimal(bill["total"]), Decimal("288000"))
        self.assertFalse(review(source(data+b"X"), singleNative=True)["ok"])

    def test_only_one_native_plain_csv_receives_larger_limits(self):
        raw = month("aws", 6000)
        file = source(raw)
        self.assertTrue(review(file, singleNative=True)["ok"])
        self.assertFalse(review(file)["ok"])
        self.assertFalse(review(file, singleNative=1)["ok"])
        self.assertFalse(review(file, file, singleNative=True)["ok"])
        self.assertFalse(review(source(gzip.compress(raw), "csv.gz"), singleNative=True)["ok"])
        self.assertFalse(review(source(raw, "tsv"), singleNative=True)["ok"])
        text = json.dumps({"version": 1, "files": [file], "singleNative": True})
        self.assertFalse(dispatch({"op": "reopen", "saved": text})["ok"])
        generic = b"date,provider,amount,currency\n" + b"2025-01-01,X,1,USD\n"*55000
        self.assertFalse(review(source(generic), singleNative=True)["ok"])

    def test_reordered_lines_preserve_interval_and_exact_cost(self):
        rows = month("aws", 240).splitlines()
        for seed in (13, 27, 42, 101, 309):
            shuffled = rows[1:]
            Random(seed).shuffle(shuffled)
            raw = b"\r\n".join([rows[0], *shuffled])
            answer = review(source(raw), singleNative=True)
            bill = answer["bills"][0]
            self.assertEqual(Decimal(bill["total"]), decimal_total(raw, "lineItem/UnblendedCost"))
            self.assertNotIn("large", bill)
            for record in bill["rows"]:
                original = shuffled[record["number"] - 2]
                self.assertEqual(record["date"], original.split(b",")[7][:10].decode())
                self.assertEqual(Decimal(record["amount"]), Decimal(original.split(b",")[10].decode()))
