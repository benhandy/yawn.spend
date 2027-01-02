"""Independent decimal ledger for generated documents. No generator or engine imports."""
import csv
from decimal import Decimal
import gzip
from hashlib import sha256
import io


def totals(blob):
    sums = {k: Decimal(0) for k in ("ai", "other", "unknown", "exception", "total")}
    samples = {}
    with gzip.open(io.BytesIO(blob), "rt", encoding="utf-8", newline="") as stream:
        rows = csv.reader(stream)
        names = next(rows)
        azure = "costInBillingCurrency" in names
        def column(ms, aws):
            return names.index(ms if azure else aws)
        price = column("costInBillingCurrency", "line_item_unblended_cost")
        currency = column("billingCurrency", "line_item_currency_code")
        service = column("meterCategory", "line_item_product_code")
        kind = column("chargeType", "line_item_line_item_type")
        resource = column("ResourceId", "identity_line_item_id")
        pricing = names.index("pricingModel") if azure else None
        for count, row in enumerate(rows, 1):
            if row[currency] != "USD":
                raise ValueError("Mixed currency in reference ledger")
            term = azure and row[pricing] in {"Reservation", "SavingsPlan", "Spot"}
            bucket = ("exception" if row[kind] != "Usage" or term else "ai"
                      if row[service] in {"AmazonBedrock", "Azure OpenAI"} else "other"
                      if row[service] in {"AmazonS3", "Storage", "AmazonEC2"} else "unknown")
            amount = Decimal(row[price])
            sums[bucket] += amount
            sums["total"] += amount
            if count == 1 or count % 25000 == 0:
                samples[count+1] = (row[resource], amount)
    samples[count+1] = (row[resource], amount)
    if azure:
        samples = {number: (sha256(identifier.lower().encode()).hexdigest(), cost)
                   for number, (identifier, cost) in samples.items()}
    return sums, count, samples
