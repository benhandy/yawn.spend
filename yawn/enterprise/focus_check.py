"""Read-only check of narrow FOCUS 1.5 Cost and Usage and Invoice Detail CSV projections."""
import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import re

from evidence.ingest import check, display, money
from .native_cost import instant


BASE = ("InvoiceIssuerName", "BillingAccountId", "InvoiceId", "BillingCurrency", "BillingPeriodStart",
        "BillingPeriodEnd", "InvoiceDetailId", "ChargeCategory", "BilledCost")
USAGE = BASE + ("ChargePeriodStart", "ChargePeriodEnd", "SubAccountId", "ServiceName", "SkuId",
                "ResourceId", "ChargeClass")
DETAIL = BASE + ("InvoiceIssueStatus", "PaymentCurrency", "PaymentCurrencyBilledCost", "ReferenceInvoiceId")
LIMIT = 1_000_000
CATEGORIES = ("Usage", "Credit", "Purchase", "Adjustment", "Tax")


def label(value):
    check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 &.,:()/_-]{0,149}", value)
          and value.strip() == value and value.lower() not in {"null", "unknown", "none", "n/a", "pending"},
          "Use a finalized issuer, invoice, line and account with the original identifiers.")
    return value


def amount(text, category):
    value = -money(text[1:]) if text.startswith("-") else money(text)
    check(category == "Adjustment" or (category == "Credit" and value <= 0)
          or (category != "Credit" and value >= 0),
          "Reversed postings or refunds need separate invoice controls.")
    return value


def rows(raw, header, maximum):
    try:
        reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        names = next(reader, [])
        check(len(names) == len(header) and set(names) == set(header),
              "Choose the supported original FOCUS column projection. Do not remove fields to force a match.")
        for n, fields in enumerate(reader, 2):
            check(len(names) == len(fields) and reader.line_num == n and n <= maximum+1,
                  "Check the FOCUS file size, columns and physical lines.")
            row = dict(zip(names, fields))
            scope = tuple(label(row[k]) for k in BASE[:3]) + tuple(row[k] for k in BASE[3:6])
            check(row["BillingCurrency"] == "USD", "This comparison requires USD throughout.")
            category = row["ChargeCategory"]
            check(category in CATEGORIES, "Unrecognized charge category.")
            yield n, row, scope, label(row["InvoiceDetailId"]), category, amount(row["BilledCost"], category)
    except (csv.Error, UnicodeError):
        raise ValueError("Use two UTF-8 CSV projections with single-line records.") from None


def compare(usage, detail):
    check(0 < len(usage) and 0 < len(detail) and len(usage)+len(detail)+4 <= LIMIT,
          "Choose two complete CSV files within the combined 1 MB limit including four framing bytes.")
    scope = None
    target = {}
    taxes = []
    categories = dict.fromkeys(CATEGORIES, 0)
    for n, row, identity, key, category, value in rows(detail, DETAIL, 1000):
        if scope is None:
            scope = identity
            start, end = instant(scope[4], n), instant(scope[5], n)
            check(start.day == end.day == 1 and start.time() == end.time() == datetime.min.time() and
                  28 <= (end-start).days <= 31 and end.date() <= datetime.now(timezone.utc).date(),
                  "Use one closed calendar month with exclusive UTC end.")
        check(identity == scope and key not in target,
              f"Invoice detail row {n} changes scope or repeats a detail ID.")
        check(row["InvoiceIssueStatus"] == "Issued" and not row["ReferenceInvoiceId"],
              "Only issued invoices without cross-invoice references qualify.")
        check(row["PaymentCurrency"] == "USD" and amount(row["PaymentCurrencyBilledCost"], category) == value,
              "Check payment and billing currency views. Do not mix settlement bases.")
        target[key] = dict(invoice_row=n, category=category, billed=value, recorded=0, source_rows=[])
        categories[category] += value
        if category == "Tax":
            taxes.append(n)
    check(taxes and len(target) > len(taxes), "Include explicit tax detail and at least one non-tax line.")
    windows = {}
    for n, row, identity, key, category, value in rows(usage, USAGE, 4096):
        check(identity == scope and key in target and target[key]["category"] == category and
              category != "Tax" and not row["ChargeClass"],
              f"Cost row {n} needs the same billing scope, non-tax category and issued detail reference.")
        a, b = instant(row["ChargePeriodStart"], n), instant(row["ChargePeriodEnd"], n)
        check(start <= a < b <= end, f"Cost row {n} lies outside the billing period.")
        # Conservative posting identity. A repeated key cannot be disambiguated
        # by changing the amount, category or invoice detail reference.
        dimensions = tuple(label(row[k]) for k in USAGE[-5:-1])
        windows.setdefault(dimensions, []).append((a, b, n))
        target[key]["source_rows"].append(n)
        target[key]["recorded"] += value
    for events in windows.values():
        previous = None
        for a, b, n in sorted(events):
            check(not previous or a >= previous,
                  f"Repeated or overlapping source at cost row {n}. Keep the comparison on hold.")
            previous = b
    checks = []
    for item in target.values():
        if item["category"] == "Tax":
            continue
        check(item["source_rows"], f"Invoice row {item['invoice_row']} has no corresponding charge.")
        difference = item["billed"] - item["recorded"]
        checks.append(dict(item, billed=display(item["billed"]), recorded=display(item["recorded"]),
                           residual=display(difference)))
    pretax = sum(categories.values()) - categories["Tax"]
    recorded = sum(item["recorded"] for item in target.values())
    differences = sum(item["residual"] != "0" for item in checks)
    return dict(schema="yawn.focus-lines.v1", supplier_assurance="unverified",
                arithmetic="unexplained_lines" if differences else "agrees", mismatched_lines=differences,
                costs_sha256=sha256(usage).hexdigest(), invoice_detail_sha256=sha256(detail).hexdigest(),
                month=start.strftime("%Y-%m"), currency="USD", recorded=display(recorded),
                pretax=display(pretax), residual=display(pretax-recorded), gross=display(sum(categories.values())),
                invoice_categories={k: display(v) for k, v in categories.items()
                                    if any(i["category"] == k for i in target.values())},
                tax_rows=taxes, comparisons=checks)


def unpack(payload):
    offset = 4 + int.from_bytes(payload[:4], "big")
    return compare(payload[4:offset], payload[offset:])


def main():
    from . import parser
    from .custody import regular
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("costs", type=Path)
    cli.add_argument("invoice", type=Path)
    args = cli.parse_args()
    try:
        def read(path):
            with regular(path, LIMIT) as (stream, size):
                data = stream.read(size + 1)
                check(len(data) == size, "The selected file changed during inspection.")
                return data

        usage, detail = read(args.costs), read(args.invoice)
        raw = len(usage).to_bytes(4, "big") + usage + detail
        check(len(raw) <= LIMIT, "Choose two complete files within the combined 1 MB limit.")
        result = parser._child(raw, "focus-detail")
    except ValueError as exc:
        result = {"hold": str(exc)}
    except (OSError, RuntimeError):
        result = {"hold": "Check file availability and local parser requirements."}
    print(json.dumps(result, indent=2))
    return 2 if "hold" in result else 3 if result["mismatched_lines"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
