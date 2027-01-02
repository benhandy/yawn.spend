"""Reproduce fictional control files without importing application code."""
import csv
from decimal import Decimal
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import sys

from . import corpus, reference


def scenarios():
    """All ordinary panels cover the same three months. Each key is a separate upload."""
    for company in corpus.COMPANIES:
        for month in range(3, 6):
            days = len(corpus.dates(month))
            # Product grows. Procurement stays level. Harbor moves capacity to AWS.
            units = {"Mosaic": month * 12, "Juniper": 48, "Harbor": (8 - month) * 12}[company]
            export = corpus.azure(company, month, units * 3 * days)
            cents = int(reference.totals(export)[0]["total"] * 100)
            gap = {("Mosaic", 4): 60_000, ("Juniper", 5): -1}.get((company, month), 0)
            invoice = corpus.azure_invoice(company, month, cents + gap)
            yield f"{company}-{month}-MCA", {"charges.csv.gz": export, "invoice.json": invoice}, gap
            if company == "Mosaic" and month == 4:
                fixed = corpus.azure(company, month, units * 3 * days, correction=gap)
                yield "Mosaic-4-MCA-reissued", {"charges.csv.gz": fixed, "invoice.json": invoice}, 0
            if company == "Harbor":
                yield f"Harbor-{month}-AWS", corpus.aws(month, gap=month - 4, run=f"run-{month}"), month - 4


def challenges():
    """Deliberate independent mutations. Never repair a supplied original."""
    source = corpus.azure("Juniper", 4, 180)
    initial = list(csv.DictReader(io.StringIO(gzip.decompress(source).decode())))

    def make(rows):
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=corpus.MCA, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        return {"charges.csv.gz": gzip.compress(output.getvalue().encode(), mtime=0)}

    # Independent posting types, same cost and opposite signs. No residual usage assigned.
    extra = []
    for kind, cost in (("Refund", "-31.07"), ("Purchase", "31.07")):
        extra.append(dict(initial[30], chargeType=kind, ResourceId=initial[30]["ResourceId"] + kind,
                          quantity="", effectivePrice="", costInBillingCurrency=cost,
                          costInPricingCurrency=cost, costInUsd=cost))
    for pricing in ("Reservation", "SavingsPlan", "Spot"):
        extra.append(dict(initial[30], pricingModel=pricing, ResourceId=initial[30]["ResourceId"] + pricing))
    yield "postings", make(initial + extra), "reported"
    yield "missing-day", make([r for r in initial if r["date"] != "2025-04-13"]), "reported"
    for reason, changes in [
        ("exchange", dict(pricingCurrency="EUR", exchangeRatePricingToBilling="1.093")),
        ("ownership", dict(SubscriptionId="SUB-22-1")),
        ("account", dict(billingAccountId="OTHER")),
        ("wrong-sign", dict(chargeType="Refund")),
        ("rate", dict(effectivePrice="0.012")),
    ]:
        yield reason, make([initial[0] | changes, *initial[1:]]), "hold"
    yield "duplicate", make(initial + initial[:1]), "hold"
    invoices = {"invoice.json": corpus.azure_invoice("Juniper", 4, 1),
                "second.json": corpus.azure_invoice("Juniper", 4, 2)}
    yield "two-invoices", make(initial) | invoices, "hold"
    aws = corpus.aws(4)
    del aws["harbor-00002.csv.gz"]
    yield "missing-part", aws, "hold"


def expected(files, gap):
    parts = [reference.totals(raw) for name, raw in files.items() if name.endswith(".csv.gz")]
    sums = {key: sum(part[0][key] for part in parts) for key in parts[0][0]}
    assert sums["total"] == sum(value for key, value in sums.items() if key != "total")
    if type(gap) is int:
        invoice = json.loads(files["invoice.json"], parse_float=Decimal)
        if "properties" in invoice:
            fields = invoice["properties"]
            amounts = [Decimal(fields[key]["value"]) for key in ("subTotal", "taxAmount", "totalAmount")]
        else:
            fields = invoice["InvoiceSummaries"][0]["BaseCurrencyAmount"]
            amounts = [Decimal(fields["TotalAmountBeforeTax"]),
                       Decimal(fields["AmountBreakdown"]["Taxes"]["TotalAmount"]), Decimal(fields["TotalAmount"])]
        before, tax, total = amounts
        assert before + tax == total and before - sums["total"] == Decimal(gap) / 100
        sums.update(before=before, tax=tax, gross=total, gap=before - sums["total"])
    return dict(rows=sum(part[1] for part in parts), usd={k: str(v) for k, v in sums.items()})


def generate(target):
    target.mkdir(parents=True, exist_ok=False)
    inventory = {}
    for section, fixtures in [("fictional", scenarios()), ("challenge", challenges())]:
        for name, files, outcome in fixtures:
            folder = target / section / name
            folder.mkdir(parents=True)
            disposition = "compare" if type(outcome) is int else outcome
            record = dict(expected=disposition, sha256={})
            if disposition != "hold":
                record.update(expected(files, outcome))
            for filename, raw in files.items():
                (folder / filename).write_bytes(raw)
                record["sha256"][filename] = sha256(raw).hexdigest()
            inventory[f"{section}/{name}"] = record
    (target / "controls.json").write_text(json.dumps(inventory, indent=2, sort_keys=True) + "\n")
    print(f"{len(inventory)} fictional scenarios. Each directory is one upload.")


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
