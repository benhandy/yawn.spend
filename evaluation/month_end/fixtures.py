"""Fictional monthly exports and invoice responses, independent of the application."""
import calendar
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys

SOURCE = Path(__file__).resolve().parents[1]


def generate(root):
    root.mkdir(exist_ok=True, parents=True)
    with (SOURCE/"full96/example/azure-full.csv").open() as f:
        originals = list(csv.DictReader(f))
    results = {}
    for company, payer, profile, increment in (("cedar", "CEDAR-427", "BP-444", 0),
                                               ("aster", "ASTER-108", "BP-108", 1250)):
        for month, rate in [(3, 5000), (4, 6000), (5, 5900), (4, 5950)]:
            fix = month == 4 and rate == 5950
            parts = [company, str(month)] + (["revised"] if fix else [])
            key = "-".join(parts)
            last = calendar.monthrange(2025, month)[1]
            first = f"2025-{month:02}-01"
            end = f"2025-{month:02}-{last}"
            ref = f"G{payer[-3:]}00{month}25"
            rows = []
            # A promotion ends on the 16th. The exercise never supplies this
            # explanation to the product. Only the movements are observable.
            for template, amount in zip(originals[::30], (rate + increment, 250 if fix else 200, 100)):
                for day in range(1, last + 1):
                    cost = amount
                    if template["meterId"] == "METER-4" and month == 4:
                        cost += 500 if day > 15 else -500
                    rows.append(dict(template, invoiceId=ref, billingAccountId=payer, billingProfileId=profile,
                                     billingPeriodStartDate=first, billingPeriodEndDate=end,
                                     date=f"2025-{month:02}-{day:02}", costInBillingCurrency=str(cost)))
            cost_file = root/(key+".csv")
            with cost_file.open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=originals[0])
                writer.writeheader()
                writer.writerows(rows)
            expected = (increment+rate)*last
            before = expected + (350 if fix else 300)*last
            tax = int(Decimal(before)*Decimal("0.08"))
            invoice = json.loads((SOURCE/"multi95/example/azure.json").read_text())
            invoice["name"] = ref
            base = "/providers/Microsoft.Billing/billingAccounts/" + payer
            invoice["id"] = base+"/invoices/"+ref
            props = invoice["properties"]
            props.update(billingProfileId=base+"/billingProfiles/"+profile,
                         invoicePeriodStartDate=first+"T00:00:00Z", invoicePeriodEndDate=end+"T00:00:00Z")
            for field in ("subTotal", "billedAmount", "taxAmount", "amountDue", "totalAmount"):
                props[field]["value"] = tax if field == "taxAmount" else (
                    before if field in ("subTotal", "billedAmount") else before+tax)
            inv_file = root/(key+".json")
            inv_file.write_text(json.dumps(invoice, indent=2)+"\n")
            with cost_file.open() as f:
                costs = list(csv.DictReader(f))
            assert sum(Decimal(x["costInBillingCurrency"]) for x in costs) == before
            assert sum(Decimal(x["costInBillingCurrency"]) for x in costs if x["meterCategory"]=="Azure OpenAI") == expected
            results[key] = dict(total=str(before), ai=str(expected), tax=str(tax), rows=len(costs),
                                csv=hashlib.sha256(cost_file.read_bytes()).hexdigest(),
                                invoice=hashlib.sha256(inv_file.read_bytes()).hexdigest(),
                                target=str((rate+increment)*last-2000 if not fix else before-11000))
    (root/"controls.json").write_text(json.dumps(results, indent=2)+"\n")


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
