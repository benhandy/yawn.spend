"""Two fictional FOCUS-style query results. Equal pretax totals can conceal two errors."""
from datetime import date, timedelta
from decimal import Decimal
import csv
import io
from pathlib import Path
import sys


def encode(columns, rows):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(columns.split())
    writer.writerows(rows)
    return stream.getvalue().encode()


def sample(shift=0):
    headings = ("InvoiceIssuerName BillingAccountId InvoiceId BillingCurrency BillingPeriodStart "
                "BillingPeriodEnd InvoiceDetailId ChargeCategory BilledCost ")
    month = date(2025, 1, 1)

    def day(offset):
        return str(month + timedelta(days=offset)) + "T00:00:00Z"

    common = ["Sample Supplier", "B-101", "INV-202501", "USD", day(0), day(31)]
    usage, invoice = [], []
    for i, (category, unit, count) in enumerate([
            ("Usage", "1000.000000000001", 31), ("Usage", "20", 31), ("Purchase", "250", 1),
            ("Credit", "-100", 1), ("Adjustment", "-0.01", 1), ("Tax", "100", 1)]):
        source = common + [f"L-{i}", category]
        if category != "Tax":
            for d in range(count):
                usage.append(source + [unit, day(d), day(d+1), "ENG", "Service", f"SKU-{i}", f"R-{i}", ""])
        billed = Decimal(unit) * count + (shift if i == 0 else -shift if i == 1 else 0)
        invoice.append(source + [str(billed), "Issued", "USD", str(billed), ""])
    return (encode(headings + "ChargePeriodStart ChargePeriodEnd SubAccountId ServiceName SkuId "
                   "ResourceId ChargeClass", usage),
            encode(headings + "InvoiceIssueStatus PaymentCurrency PaymentCurrencyBilledCost ReferenceInvoiceId", invoice))


if __name__ == "__main__":
    target = Path(sys.argv[1])
    target.mkdir(parents=True, exist_ok=False)
    usage, issued = sample()
    (target/"usage.csv").write_bytes(usage)
    (target/"detail.csv").write_bytes(issued)
    (target/"offset.csv").write_bytes(sample(125)[1])
