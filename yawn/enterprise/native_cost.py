"""Closed allowlist of cost projections. No account guessing or unit conversions."""
from datetime import datetime, timedelta
from hashlib import sha256
from io import BytesIO, StringIO, TextIOWrapper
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
SINGLE_CSV_ROWS = 12_000
SINGLE_CSV_BYTES = 4_000_000


def cost_stream(raw, max_rows):
    """The larger allocation is reserved for a single, uncompressed native CSV."""
    check(type(max_rows) is int and (1 <= max_rows <= 4096 or max_rows == SINGLE_CSV_ROWS),
          "Use a supported cost record limit.")
    maximum = SINGLE_CSV_BYTES if max_rows == SINGLE_CSV_ROWS else LIMIT
    check(0 < len(raw) <= maximum, f"Use an uncompressed cost CSV up to {maximum:,} bytes.")
    if len(raw) > LIMIT:
        # Bound worst-case column allocation before csv.reader visits a physical line.
        check(all(m.end() - m.start() <= 65_536 for m in re.finditer(rb"[^\r\n]+", raw)),
              "A line exceeds 65,536 bytes. Request a supported single-line cost export.")
    return TextIOWrapper(BytesIO(raw), encoding="utf-8-sig", newline="")


def instant(value, n):
    check(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.0+)?Z", value),
          f"Row {n} needs an explicit UTC timestamp ending in Z.")
    try:
        return datetime.fromisoformat(value[:-1])
    except ValueError:
        raise ValueError(f"Check the calendar date on row {n}.") from None


# Unmapped columns cannot be assumed harmless. Permit documented descriptive
# fields and known alternate prices, never an arbitrary invoice or adjustment.
FOCUS_META = set("""
BillingAccountName BillingAccountType ChargeDescription ChargeFrequency ConsumedQuantity
ConsumedUnit ContractedCost ContractedUnitPrice EffectiveCost InvoiceIssuerName ListCost
ListUnitPrice PricingCategory PricingCurrency PricingQuantity PricingUnit PublisherName
RegionId RegionName ResourceId ResourceName ResourceType ServiceCategory ServiceSubcategory
SkuId SkuMeter SkuPriceDetails SkuPriceId SubAccountName SubAccountType Tags
x-ExportRegion x-ReportVersion AvailabilityZone InvoiceId
""".split())
CUR_META = set("""
bill/BillType bill/BillingEntity bill/InvoicingEntity bill/InvoiceId identity/TimeInterval
lineItem/NetUnblendedCost lineItem/NetUnblendedRate lineItem/AvailabilityZone
lineItem/BlendedCost lineItem/BlendedRate lineItem/LineItemDescription lineItem/Operation
lineItem/ResourceId lineItem/TaxType lineItem/UnblendedRate lineItem/UsageAmount
pricing/publicOnDemandCost pricing/publicOnDemandRate pricing/term pricing/unit pricing/currency
pricing/RateCode pricing/RateId pricing/PurchaseOption pricing/LeaseContractLength pricing/OfferingClass
product/ProductName product/servicecode product/region product/sku product/location product/productFamily
lineItem/UsageType lineItem/LegalEntity lineItem/NormalizationFactor lineItem/NormalizedUsageAmount
x-ExportRegion x-ReportVersion
""".split())


# Some full FOCUS exports include empty commitment or reservation columns
# on ordinary usage. Their presence alone does not change the selected basis.
EMPTY_ONLY = set("""
CapacityReservationId CapacityReservationStatus CommitmentDiscountCategory
CommitmentDiscountId CommitmentDiscountName CommitmentDiscountQuantity CommitmentDiscountStatus
CommitmentDiscountType CommitmentDiscountUnit
""".split())


def schema(headers):
    folded = {h.strip().casefold() for h in headers}
    check(0 < len(headers) <= 256 and len(headers) == len(folded) and "" not in folded,
          "Use one header per column. Remove blank or duplicate headings at the source.")
    fields = [layout for layout in (CUR, FOCUS) if set(layout) <= set(headers)]
    check(len(fields) == 1, "Choose an AWS legacy CUR or FOCUS usage CSV with account IDs, "
          "service, billing boundaries and UTC charge intervals. For a statement use Spending.")
    layout = fields[0]
    extra = set(headers) - set(layout) - (CUR_META if layout == CUR else FOCUS_META | EMPTY_ONLY)
    if extra:
        position = min(headers.index(h)+1 for h in extra)
        raise ValueError(f"Unmapped column at position {position}. Request a supported service extract. "
                         "Never drop a project, credit or total to pass.")
    return layout


def project(raw, *, max_rows=500):
    try:
        with cost_stream(raw, max_rows) as stream:
            reader = csv.reader(stream, strict=True)
            headers = next(reader, [])
            layout = schema(headers)
            return _read(reader, headers, layout, sha256(raw).hexdigest(), max_rows)
    except (UnicodeError, csv.Error):
        raise ValueError("Check UTF-8 encoding and CSV quoting. Use the original comma-separated export.") from None


def _read(reader, headers, layout, digest, max_rows):
    aws = layout == CUR
    seen, totals, lines = {}, {}, []
    for n, row in enumerate(reader, 2):
        check(n <= max_rows + 1, f"Check row {n}. Use at most {max_rows} single-line records. "
              "Keep the original intact and use a larger review tool for this export.")
        check(reader.line_num == n and len(row) == len(headers),
              f"Check row {n}. Request a complete record with one line and all the expected columns.")
        item = dict(zip(headers, row))
        payer, account, service, start, end, first, last, unit, kind, cost, ref, *extra = (
            item[field] for field in layout)
        provider = "AWS" if aws else ref
        check(unit == "USD" and kind == "Usage" and not any(extra),
              f"Row {n} needs USD Usage without adjustments. Keep credits, fees and corrections separate.")
        if aws:
            check(re.fullmatch("[0-9]{12}", payer) and re.fullmatch("[0-9]{12}", account)
                  and identifier(ref) and ref.casefold() not in {"pending", "na", "unassigned"}
                  and item.get("bill/BillType", "Anniversary") == "Anniversary",
                  f"Check payer, usage account, bill type and line ID on row {n}.")
        else:
            check(not any(item.get(key) for key in EMPTY_ONLY),
                  f"Row {n} includes a reservation or commitment. Request a separate usage breakdown.")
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
        invoice = item.get("bill/InvoiceId" if aws else "InvoiceId")
        check(not item.get("lineItem/TaxType"), "Request service usage separately from tax.")
        entity, seller = item.get("bill/BillingEntity"), item.get("bill/InvoicingEntity")
        if not lines:
            version = item.get("x-ReportVersion")
            origin = (entity, seller)
            identity = (label, a, b, invoice)
        check(item.get("x-ReportVersion") == version,
              f"Mixed report versions on row {n}. Request one complete revision for the month.")
        check(origin == (entity, seller), "Multiple invoice issuers. Request a single-issuer export.")
        check(identity == (label, a, b, invoice), f"Row {n} changes the account, service, invoice or month. "
              "Request a complete single-scope report.")
        value = money(cost)
        key = ref if aws else (x, y, value, item.get("ResourceId"), item.get("SkuId"),
                               item.get("SkuPriceId"), item.get("RegionId"))
        check(key not in seen, f"Resolve the repeated source record at row {n} "
              f"(first seen on row {seen.get(key)}). Request the complete original with distinct records.")
        seen[key] = n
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
    for field in (entity, seller, invoice):
        check(field is None or (len(field) <= 150 and field.isprintable()), "Check issuer and invoice identifiers.")
    return dict(invoice=invoice, entity=entity, seller=seller, rule="cost-v1", profile=AWS if aws else STANDARD, digest=digest,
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

def returning(previous, report):
    """Recognize scope continuity only. Unequal months still cannot be compared."""
    return (previous["through"] == previous["end"] and report["through"] == report["end"]
            and previous["end"] < report["start"]
            and all(previous[k] == report[k] for k in ("rule", "schema", "profile", "label")))
