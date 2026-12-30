"""A fictional fiscal year. No application imports or production calculations."""
import calendar
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys


REFERENCE = Path(__file__).resolve().parents[1]
# Daily direct AI rate, target for the month, daily infrastructure.
PLAN = [(3200, 100000, 175), (3350, 102000, 175), (3400, 106000, 175),
        (3650, 110000, 200), (3900, 120000, 200), (4300, 128000, 200),
        (4150, 132000, 200), (4850, 140000, 200), (5125, 142000, 200),
        (5000, 160000, 200), (6000, 178000, 200), (5900, 180900, 200)]


def generate(dest):
    dest.mkdir(parents=True, exist_ok=False)
    initial = {}
    with (REFERENCE/"full96/example/azure-full.csv").open() as f:
        templates = list(csv.DictReader(f))[::30]
    assert len(templates) == 3
    for index, (rate, target, storage) in enumerate(PLAN):
        y, m = divmod(5 + index, 12)
        year, month = 2024 + y, m + 1
        last = calendar.monthrange(year, month)[1]
        period = f"{year}-{month:02}"
        for revised in range(2 if month in (1, 4) else 1):
            key = period + ("-v2" if revised else "")
            folder = dest/key
            folder.mkdir()
            invoice = json.loads((REFERENCE/"multi95/example/azure.json").read_text())
            code = f"G427{year}{month:02}"
            invoice["name"] = code
            invoice["id"] = invoice["id"].rsplit("/", 1)[0] + "/" + code
            props = invoice["properties"]
            start, end = period+"-01", period+f"-{last:02}"
            props.update(invoicePeriodStartDate=start+"T00:00:00Z", invoicePeriodEndDate=end+"T00:00:00Z")
            shift = 50 if revised and month == 4 else 0
            # A changed tax line in January does not affect pretax cost.
            tax_delta = 125 if revised and month == 1 else 0
            bills = (rate-shift, storage+shift, 100)
            amounts = [last*x for x in bills]
            total = sum(amounts)
            assert (total*8) % 100 == 0
            tax = total*8//100+tax_delta
            for field, value in (("subTotal", total), ("billedAmount", total), ("taxAmount", tax),
                                 ("totalAmount", total+tax), ("amountDue", total+tax)):
                props[field]["value"] = value
            doc = folder/"invoice.json"
            doc.write_text(json.dumps(invoice, indent=2)+"\n")
            source = folder/"cost.csv"
            with source.open("w", newline="") as f:
                write = csv.DictWriter(f, fieldnames=templates[0])
                write.writeheader()
                for n, (template, base) in enumerate(zip(templates, bills)):
                    for day in range(1, last+1):
                        # Early and late daily movements offset exactly. No driver is asserted.
                        delta = (day - (last+1-day)) * (3 if n == 0 else 1)
                        write.writerow(dict(template, invoiceId=code, billingPeriodStartDate=start,
                                            billingPeriodEndDate=end, date=period+f"-{day:02}",
                                            costInBillingCurrency=str(base+delta)))
            initial[key] = dict(ai=str(amounts[0]), total=str(total), tax=str(tax), rows=last*3,
                                target=str(target), invoice=sha256(doc.read_bytes()).hexdigest(),
                                csv=sha256(source.read_bytes()).hexdigest())
    (dest/"controls.json").write_text(json.dumps(initial, indent=2)+"\n")
    return initial


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
