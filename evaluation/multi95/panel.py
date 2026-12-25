"""Synthetic, deterministic Azure evidence. No application imports or network."""
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal
import csv
import hashlib
import io
import json


# Different month lengths, leap year, year boundary, structured files and layouts.
MONTHS = ((2023, 2), (2023, 12), (2024, 1), (2024, 2), (2024, 4), (2024, 7),
          (2024, 9), (2024, 12), (2025, 1), (2025, 2), (2025, 4), (2025, 6))
PRICES = ("14766.99", "0.000000000001", "91.56", "433.429102", "0",
          "2212.08", "31798", "165.369412732648")
CHANGES = ("0", "144.30", "-80.01", "0.01", "0", "-80", "51532.98", "0.000000000001")
COLUMNS = """invoiceId billingAccountId billingProfileId billingPeriodStartDate
billingPeriodEndDate date SubscriptionId meterId meterCategory publisherType
chargeType billingCurrency pricingModel costInBillingCurrency""".split()
CONTROLS = """subTotal taxAmount totalAmount billedAmount amountDue azurePrepaymentApplied
creditAmount freeAzureCreditApplied""".split()


def specimen(i, j):
    year, month = MONTHS[i]
    first = date(year, month, 1)
    days = monthrange(year, month)[1]
    last = first + timedelta(days=days-1)
    ref, account, profile = f"G95{i:02}{j:05}", f"ACT-{i:04}", f"BP-{i:04}-{j}"
    root = f"/providers/Microsoft.Billing/billingAccounts/{account}"
    props = dict(documentType="Invoice", status="Due", isMonthlyInvoice=True,
                 billingProfileId=f"{root}/billingProfiles/{profile}",
                 invoicePeriodStartDate=f"{first}T00:00:00Z", invoicePeriodEndDate=f"{last}T00:00:00Z")
    invoice = dict(name=ref, type="Microsoft.Billing/billingAccounts/invoices",
                   id=f"{root}/invoices/{ref}", properties=props)
    pattern = "%m/%d/%Y" if (i+j) % 2 else "%Y-%m-%d"
    series = []
    base = Decimal(PRICES[j])
    meters = 2 if j in (2, 3, 6, 7) else 1
    for n in range(days):
        for meter in range(meters):
            usage = base * (1 + n % 4 + meter)
            values = [ref, account, profile, first.strftime(pattern), last.strftime(pattern),
                      (first + timedelta(days=n)).strftime(pattern), f"sub-{i:03}",
                      f"meter-{meter:03}", "Azure OpenAI", "Microsoft", "Usage", "USD",
                      "OnDemand", format(usage, "f")]
            series.append(dict(zip(COLUMNS, values)))
    # Oracle computed directly from the repeating price schedule, without parsing any records.
    cycles, partial = divmod(days, 4)
    units = (10 * cycles + partial * (partial + 1) // 2) * meters + (meters - 1) * days
    cost = base * units
    delta = Decimal(CHANGES[j])
    before = cost + delta
    tax = Decimal("0" if j in (1, 4) else f"{i * 97 + j * 3}.32")
    gross = before + tax
    for key, value in zip(CONTROLS, (before, tax, gross, before, gross, 0, 0, 0)):
        props[key] = {"currency": "USD", "value": value}
    oracle = dict(before=before, tax=tax, total=gross, cost=cost, delta=delta)
    return invoice, series, {key: format(value, "f") for key, value in oracle.items()}


def edits():
    for key in CONTROLS:
        yield f"missing-{key}", lambda d, r, k=key: d["properties"].pop(k)
        yield f"currency-{key}", lambda d, r, k=key: d["properties"][k].update(currency="EUR")
        yield f"conflicting-{key}", lambda d, r, k=key: d["properties"][k].update(value=Decimal("932.67"))
    for key, value in (
        ("isMonthlyInvoice", False), ("isMonthlyInvoice", "false"),
        ("status", "Void"), ("status", "Paid"), ("documentType", "CreditNote"),
        ("invoicePeriodStartDate", "2025-01-02T00:00:00Z"),
        ("invoicePeriodEndDate", "2025-01-29T00:00:00Z"),
        ("billingProfileId", "/providers/Microsoft.Billing/billingAccounts/OTHER/billingProfiles/xx"),
        ("refundDetails", {"amountRefunded": {"value": 3, "currency": "USD"}}),
        ("rebillDetails", {"invoiceDocumentId": "G111111"})):
        yield f"{key}-{value!s}"[:35], lambda d, r, k=key, v=value: d["properties"].update({k: v})
    yield "resource-path", lambda d, r: d.update(id=d["id"].replace("/invoices/", "/adjustments/"))
    yield "wrong-name", lambda d, r: d.update(name="G000000")
    yield "wrong-resource", lambda d, r: d.update(type="Microsoft.Billing/billingAccounts/payments")
    yield "missing-first", lambda d, r: r.pop(0)
    yield "missing-last", lambda d, r: r.pop()
    yield "missing-day", lambda d, r: r.__setitem__(slice(None), [x for x in r if x["date"] != r[12]["date"]])
    yield "duplicate", lambda d, r: r.append(r[3])
    yield "same-meter-day", lambda d, r: r.append(dict(r[2], costInBillingCurrency="730.111"))
    for key in ("invoiceId", "billingAccountId", "billingProfileId"):
        def change_all(d, r, key=key):
            for row in r:
                row[key] = "OTHER"
        yield f"unrelated-{key}", change_all
    for key, value in (
        ("invoiceId", "G000001"), ("billingAccountId", "ACT-8888"), ("billingProfileId", "BP-0000-99"),
        ("date", "2023-02-29"), ("SubscriptionId", "sub-555"), ("meterId", ""),
        ("meterCategory", "Storage"), ("chargeType", "Purchase"), ("chargeType", "Refund"),
        ("publisherType", "Marketplace"), ("billingCurrency", "CAD"), ("pricingModel", "Reservation"),
        ("costInBillingCurrency", "-1.03"), ("costInBillingCurrency", "0.0000000000001"),
        ("costInBillingCurrency", ""), ("costInBillingCurrency", "1,000.00"),
        ("billingPeriodEndDate", "2025-05-14"), ("billingPeriodStartDate", "2025-05-10")):
        yield f"row-{key}-{value}", lambda d, r, k=key, v=value: r[4].update({k: v})


def encode(i, j, doc, series):
    # Preserve JSON numbers exactly without a float roundtrip.
    raw = json.dumps(doc, default=lambda v: "@" + format(v, "f"), sort_keys=True)
    import re
    raw = re.sub(r'"@([0-9.]+)"', r'\1', raw)
    offset = (i + 3 * j) % len(COLUMNS)
    columns = COLUMNS[offset:] + COLUMNS[:offset]
    data = io.StringIO(newline="")
    writer = csv.writer(data, quoting=csv.QUOTE_ALL if i % 3 == 1 else csv.QUOTE_MINIMAL,
                        lineterminator="\n" if j % 2 else "\r\n")
    writer.writerow([k.upper() if i % 3 == 2 else k for k in columns])
    for row in (reversed(series) if i % 2 else series):
        writer.writerow([row[k] for k in columns])
    return raw.encode(), data.getvalue().encode("utf-8-sig" if i % 3 == 0 else "utf-8")


def cases():
    for i in range(len(MONTHS)):
        for j in range(len(PRICES)):
            doc, series, answer = specimen(i, j)
            yield f"{i}.{j}.compare", *encode(i, j, doc, series), answer
    for n, (name, edit) in enumerate(edits()):
        for j in range(len(PRICES)):
            i = (n + j) % len(MONTHS)
            doc, series, _ = specimen(i, j)
            edit(doc, series)
            yield f"{i}.{j}.{name}", *encode(i, j, doc, series), None


def fingerprint():
    digest = hashlib.sha256()
    for name, doc, csv_data, oracle in cases():
        for blob in (name.encode(), doc, csv_data, json.dumps(oracle, sort_keys=True).encode()):
            digest.update(len(blob).to_bytes(8, "big"))
            digest.update(blob)
    return digest.hexdigest()


if __name__ == "__main__":
    print(fingerprint())
