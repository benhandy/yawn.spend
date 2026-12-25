"""Closed allowlist of cost projections. No account guessing or unit conversions."""
from datetime import datetime, timedelta
from hashlib import sha256
from io import StringIO
import csv
import re

from evidence.ingest import check, money, display
from .close_math import HEADER, identifier

CUR = ("bill/PayerAccountId", "lineItem/UsageAccountId", "lineItem/ProductCode",
       "bill/BillingPeriodStartDate", "bill/BillingPeriodEndDate",
       "lineItem/UsageStartDate", "lineItem/UsageEndDate", "lineItem/CurrencyCode",
       "lineItem/LineItemType", "lineItem/UnblendedCost", "identity/LineItemId")
FOCUS = ("BillingAccountId", "SubAccountId", "ServiceName", "BillingPeriodStart",
         "BillingPeriodEnd", "ChargePeriodStart", "ChargePeriodEnd", "BillingCurrency",
         "ChargeCategory", "BilledCost", "ProviderName", "ChargeClass")
AWS = "AWS CUR · unblended cost"
STANDARD = "FOCUS · billed cost"
LIMIT = 1_000_000


def instant(value, n):
    check(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.0+)?Z", value),
          f"Row {n} needs an explicit UTC timestamp ending in Z.")
    try:
        return datetime.fromisoformat(value[:-1])
    except ValueError:
        raise ValueError(f"Check the calendar date on row {n}.") from None


def schema(headers):
    folded = {h.strip().casefold() for h in headers}
    check(0 < len(headers) <= 256 and len(headers) == len(folded) and "" not in folded,
          "Use one header per column. Remove blank or duplicate headings at the source.")
    fields = [layout for layout in (CUR, FOCUS) if set(layout) <= set(headers)]
    check(len(fields) == 1, "Choose an AWS legacy CUR or FOCUS usage CSV with account IDs, "
          "service, billing boundaries and UTC charge intervals. For a statement use Spending.")
    layout = fields[0]
    other = FOCUS if layout == CUR else CUR
    check(not folded.intersection(x.casefold() for x in other) and
          not folded.intersection({"amount", "currency", "total", "tax", "credit", "payment",
                                   "amountdue", "amount due", "costinbillingcurrency"}),
          "Conflicting measures. Request a single cost report without extra financial summaries.")
    return layout


def project(raw):
    check(0 < len(raw) <= LIMIT, "Choose one uncompressed CSV up to 1 MB.")
    try:
        reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        headers = next(reader, [])
        layout = schema(headers)
        return _read(reader, headers, layout, sha256(raw).hexdigest())
    except (UnicodeError, csv.Error):
        raise ValueError("Check UTF-8 encoding and CSV quoting. Use the original comma-separated export.") from None


def _read(reader, headers, layout, digest):
    aws = layout == CUR
    seen, totals, lines = set(), {}, []
    for n, row in enumerate(reader, 2):
        check(n <= 501 and reader.line_num == n and len(row) == len(headers),
              f"Check row {n}. Use at most 500 single-line records with every column.")
        item = dict(zip(headers, row))
        payer, account, service, start, end, first, last, unit, kind, cost, ref, *extra = (
            item[field] for field in layout)
        provider = "AWS" if aws else ref
        check(unit == "USD" and kind == "Usage" and not any(extra),
              f"Row {n} needs USD Usage without adjustments. Keep credits, fees and corrections separate.")
        if aws:
            check(re.fullmatch("[0-9]{12}", payer) and re.fullmatch("[0-9]{12}", account)
                  and identifier(ref) and item.get("bill/BillType", "Anniversary") == "Anniversary",
                  f"Check payer, usage account, bill type and line ID on row {n}.")
        else:
            ref = f"row{n}"
        check(all(identifier(x) and "/" not in x for x in (account, provider, payer, service)),
              f"Row {n} needs unambiguous account, provider and service identifiers.")
        scope = "/".join((provider, payer, service))
        label = f"{account} / {scope}"
        check(len(label) <= 72, "Account and service references exceed this budget’s 72-character limit.")
        a, b, x, y = (instant(v, n) for v in (start, end, first, last))
        check(a.day == b.day == 1 and a.time() == b.time() == datetime.min.time()
              and 28 <= (b-a).days <= 31 and a <= x < y <= b and
              (y-timedelta(microseconds=1)).date() == x.date(),
              f"Check row {n}. Use a single UTC calendar month with charges inside one UTC day each.")
        if not lines:
            identity = (label, a, b)
        check(identity == (label, a, b), f"Row {n} changes the account, service or month. "
              "Request a complete single-scope report.")
        key = ref if aws else tuple(row)
        check(key not in seen, f"Resolve the repeated source record at row {n} before importing.")
        seen.add(key)
        value = money(cost)
        if aws and item.get("lineItem/NetUnblendedCost"):
            check(money(item["lineItem/NetUnblendedCost"]) == value,
                  f"Row {n} has a separate net cost. Check discounts before comparing.")
        date = x.date().isoformat()
        totals[date] = totals.get(date, 0) + value
        lines.append(dict(number=n, ref=ref, start=first, end=last, amount=cost))
    check(lines, "Include at least one closed day of usage.")
    rows = []
    for i, (day, value) in enumerate(sorted(totals.items())):
        expected = (a+timedelta(days=i)).date().isoformat()
        check(day == expected, f"Missing {expected}. Request all days from the first. Never assume zero.")
        amount = display(value)
        check(re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,2})?", amount),
              f"USD on {day} cannot fit this budget exactly. Use a source with exact cent totals. Do not round.")
        rows.append([day, amount])
    return dict(rule="cost-v1", profile=AWS if aws else STANDARD, digest=digest,
                schema=sha256("\n".join(sorted(headers)).encode()).hexdigest(),
                account=account, scope=scope, label=label, provider=provider, payer=payer, service=service,
                start=str(a.date()), end=str((b-timedelta(days=1)).date()), through=rows[-1][0],
                total=display(sum(totals.values())), rows=rows, lines=lines)


def evidence(report):
    # Aggregate references are internal coordinates. Keep original rows in the brief.
    stream = StringIO()
    stream.write(HEADER + "\n")
    writer = csv.writer(stream, lineterminator="\n")
    for day, amount in report["rows"]:
        writer.writerow(["usage", "cost-" + report["digest"], report["account"], report["scope"],
                         report["start"], report["end"], "USD", "service", day, "ALL", day, amount])
    return stream.getvalue()
