"""Independent synthetic supplier controls. No imports from the application."""
from calendar import monthrange
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import corpus, reference


def encoded(record):
    return (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()


def number(value):
    return format(value.normalize(), "f")


def cycle(provider, month, *, gap=0):
    days = monthrange(2025, month)[1]
    scope = dict(provider=provider, currency="USD", start=f"2025-{month:02}-01", end=f"2025-{month:02}-{days}")
    if provider == "Azure":
        # Three independently named groups. The fifth month has a one-time spike.
        count = days * 3 * (20 if month == 5 else 8)
        actual = corpus.azure("Mosaic", month, count)
        cents = sum(100 + i % 6263 + (month*11 if i // days % 3 == 0 else 0) for i in range(count))
        files = {"mosaic.csv.gz": actual, "invoice.json": corpus.azure_invoice("Mosaic", month, cents + gap)}
        scope.update(payer="ORG-11", profile="BP-11", issuer="Microsoft Azure", run=None,
                     ref=f"MCA-11-{month}", count=count)
    elif provider == "AWS":
        files = corpus.aws(month, run=f"harbor-2025-{month:02}", gap=gap)
        cents = days * 24 * (400 + month*110 + 201)
        scope.update(payer="999999999999", profile="", issuer="Amazon Web Services, Inc.",
                     run=f"harbor-2025-{month:02}", ref=f"AB-{month:02}", count=days * 48)
    else:
        raise ValueError("Unknown fixture")
    # Re-read every delivered amount and compare to the separate tariff control.
    ledgers = [reference.totals(data) for name, data in files.items() if name.endswith(".csv.gz")]
    sums = {k: sum(totals[k] for totals, _, _ in ledgers) for k in ("ai", "other", "unknown", "total")}
    if (sum(n for _, n, _ in ledgers) != scope["count"] or sums["total"] * 100 != cents or
            sums["ai"] + sums["other"] + sums["unknown"] != sums["total"]):
        raise ValueError("Synthetic tariff control differs from delivery")
    before = (Decimal(cents) + gap) / 100
    tax = (before * Decimal("0.08")).quantize(Decimal("0.01"), rounding="ROUND_HALF_UP")
    sums.update(before_tax=before, tax=tax, gross=before+tax)
    inventory = {k: dict(bytes=len(data), sha256=sha256(data).hexdigest()) for k, data in files.items()}
    support = encoded(dict(source="Generated USD-only calendar month. Fictional payer and invoice.",
                           filters="All generated service lines", billing=scope, cost_cents=cents,
                           invoice_gap_cents=gap, tax_rate="8%", rounding="Half up to one cent"))
    register = encoded(dict(schema="yawn.supplier-controls.v1", source="synthetic",
                            provenance_sha256=sha256(support).hexdigest(),
                            checks=dict(delivery_inventory=True, billing_scope=True, query_filters=True,
                                        invoice_authority=True, accounting_basis=True, independent_totals=True),
                            expected=dict(files=inventory, scope=scope,
                                          usd={k: number(v) for k, v in sums.items()})))
    return files, register, support


def generate(root):
    root.mkdir(parents=True, exist_ok=False)
    pins = {}
    for provider in ("Azure", "AWS"):
        for month in range(1, 13):
            key = f"{provider}-2025-{month:02}"
            folder = root / key
            files, register, support = cycle(provider, month)
            (folder/"originals").mkdir(parents=True)
            for name, data in files.items():
                (folder/"originals"/name).write_bytes(data)
            (folder/"register.json").write_bytes(register)
            (folder/"provenance.json").write_bytes(support)
            pins[key] = sha256(register).hexdigest()
    (root/"pins.json").write_bytes(encoded(pins))
    print("Two separate fictional organizations. Twelve deliveries per organization.")


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
