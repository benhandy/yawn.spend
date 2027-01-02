"""Synthetic Azure preflight. No application parser, classification or reconciliation imports."""
import gzip
import json
from evaluation.review98.cedar import documents


def cases():
    march = documents("march")
    april = documents("april")
    invoice = march["march.json"]
    report = gzip.decompress(march["march.csv.gz"])
    yield "match", march
    yield "no_invoice", {"month.csv": report}
    yield "invoice_only", {"invoice.json": invoice}
    yield "multipart_gap", april
    yield "missing_part", {k: v for k, v in april.items() if k != "part2.csv.gz"}
    yield "missing_manifest", {k: v for k, v in april.items() if k != "manifest.json"}
    yield "two_controls", {**march, "copy.json": invoice}
    yield "two_reports", {**march, "copy.csv": report}
    yield "gzip_invoice", {"month.csv": report, "invoice.json.gz": gzip.compress(invoice, mtime=0)}

    def paired(control):
        return {"month.csv": report, "invoice.json": control}

    for key, old, new in (
        ("other_account", b"CEDAR-427", b"CEDAR-429"),
        ("other_profile", b"BP-444", b"BP-445"),
        ("other_invoice", b"G95000325", b"G95000326"),
        ("currency", b"USD", b"EUR"),
        ("short_period", b"03-31T", b"03-30T"),
        ("tax_conflict", b"11160", b"11161"),
    ):
        assert old in invoice
        yield key, paired(invoice.replace(old, new))

    for key, field, value in (
        ("discount", "discountAmount", {"currency": "USD", "value": 40}),
        ("credit", "creditAmount", {"currency": "USD", "value": 40}),
        ("other_profile_account", "billingProfileId",
         "/providers/Microsoft.Billing/billingAccounts/CEDAR-429/billingProfiles/BP-444"),
        ("missing_profile", "billingProfileId", None),
        ("missing_due", "amountDue", None),
        ("not_monthly", "isMonthlyInvoice", False),
    ):
        obj = json.loads(invoice)
        if value is None:
            del obj["properties"][field]
        else:
            obj["properties"][field] = value
        yield key, paired(json.dumps(obj).encode())

    # Remove March 12 across all services. Double March 13 amounts to preserve the total.
    partial = []
    for row in report.decode().splitlines():
        fields = row.split(",")
        if fields[5] == "2025-03-12":
            continue
        if fields[5] == "2025-03-13":
            fields[13] = str(2 * int(fields[13]))
        partial.append(",".join(fields))
    yield "missing_day", {"month.csv": ("\r\n".join(partial)+"\r\n").encode(), "invoice.json": invoice}

    # Put an additional entity into a single row, with all other IDs and costs intact.
    yield "mixed_accounts", {"month.csv": report.replace(b"CEDAR-427", b"CEDAR-429", 1), "invoice.json": invoice}
    yield "mixed_profiles", {"month.csv": report.replace(b"BP-444", b"BP-445", 1), "invoice.json": invoice}
