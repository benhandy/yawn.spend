"""Independent schedules, closed-form answers and deterministic CSV renderings."""
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
import csv
import io
import json


AZ = """invoiceId billingAccountId billingProfileId billingPeriodStartDate billingPeriodEndDate
date subscriptionId meterId meterCategory publisherType chargeType billingCurrency
pricingModel costInBillingCurrency ResourceId""".split()
AWS = """identity/LineItemId bill/PayerAccountId bill/BillingPeriodStartDate bill/BillingPeriodEndDate
lineItem/UsageAccountId lineItem/ProductCode lineItem/LineItemType lineItem/UsageStartDate
lineItem/UsageEndDate lineItem/CurrencyCode lineItem/UnblendedCost bill/InvoiceId
bill/BillingEntity bill/InvoicingEntity""".split()
PRODUCTS = {
    "Azure": ("Azure OpenAI", "Storage", "Virtual Machines", "AI Backup Tools"),
    "AWS": ("AmazonBedrock", "AmazonS3", "AmazonEC2", "BedrockBackupAI"),
}
MONTHS = ((2023, 2), (2023, 12), (2024, 1), (2024, 2), (2024, 3), (2024, 6),
          (2024, 9), (2024, 11), (2025, 2), (2025, 4), (2025, 7), (2025, 12))
DAY = timedelta(days=1)


def midnight(d):
    return str(d) + "T00:00:00Z"


def charges(first, days, variant):
    # A schedule is (bucket, account index, resource index, daily price, omitted dates).
    ai, infrastructure, compute, unclear = range(4)
    unit = Decimal("3681.12") + Decimal(days)
    baseline = [(ai, 0, 0, unit, ()), (infrastructure, 0, 0, Decimal("1099.50"), ()),
                (compute, 0, 0, Decimal(777), ()), (unclear, 0, 0, Decimal("8.83"), ())]
    if variant == "no-ai":
        return baseline[1:]
    if variant == "all-ai":
        return baseline[:1]
    if variant == "unclassified":
        return baseline[-1:]
    if variant == "same-price":
        return [(category, 0, 0, unit, ()) for category in range(4)]
    if variant == "zero-rows":
        return baseline[:1] + [(compute, 0, 0, Decimal(0), ())]
    if variant == "subcent":
        return baseline[1:] + [(ai, 0, 0, Decimal("819.000000000001"), ())]
    if variant == "large":
        return baseline[1:] + [(ai, 0, 0, Decimal("900719925474.09"), ())]
    if variant == "member":
        return baseline + [(ai, 1, 0, unit, ())]
    if variant == "separate-resources":
        return baseline + [(ai, 0, 1, unit, ())]
    if variant == "two-members":
        return baseline + [(ai, a, 0, unit, ()) for a in (1, 2)]
    if variant == "sparse-member":
        return baseline + [(ai, 2, 0, unit, (days-2,))]
    missed = {
        "missing-edge": (0,), "missing-middle": (days//2,), "missing-last": (days-1,),
        "weekdays-only": tuple(i for i in range(days) if (first + i*DAY).weekday() >= 5),
        "burst": tuple(range(2, days)), "onboard": tuple(range(10)),
    }.get(variant)
    if missed:
        return baseline[1:] + [(ai, 0, 0, unit, missed)]
    if variant == "all-gap":
        return [(c, a, r, p, (12, 13)) for c, a, r, p, _ in baseline]
    return baseline


def make(provider, cycle, variant):
    year, month = MONTHS[cycle]
    first = date(year, month, 1)
    days = monthrange(year, month)[1]
    end = first + days*DAY
    fmt = "%m/%d/%Y" if cycle % 2 else "%Y-%m-%d"
    ref = f"G{year}{month:02}891"
    payer = str(200000000000 + cycle)
    schedule = charges(first, days, variant)
    by_type = [Decimal(0)] * 4
    count, comparable = 0, True
    rows = []
    for category, account, resource, rate, omit in schedule:
        by_type[category] += (days - len(omit)) * rate
        count += days - len(omit)
        if omit or (provider == "AWS" and account):
            comparable = False
        product = PRODUCTS[provider][category]
        for n in range(days):
            if n in omit:
                continue
            d = first + n*DAY
            if provider == "Azure":
                sub = f"sub-{account}"
                arm = f"/subscriptions/{sub}/resourceGroups/demo/providers/Fictional.Resources/items/r{resource}"
                row = [ref, "CEDAR-AB", f"BP-{cycle}", first.strftime(fmt), (end-DAY).strftime(fmt),
                       d.strftime(fmt), sub, f"meter-{category}", product, "Microsoft", "Usage",
                       "USD", "OnDemand", str(rate), arm]
                rows.append(dict(zip(AZ, row)))
            else:
                start = midnight(d)
                stop = midnight(d + DAY)
                if variant == "separate-resources" and category == 0:
                    midday = str(d) + "T12:00:00Z"
                    if resource:
                        start = midday
                    else:
                        stop = midday
                row = [f"entry-{len(rows)+1}", payer, midnight(first), midnight(end),
                       str(int(payer) + account), product, "Usage", start, stop, "USD",
                       str(rate), ref, "AWS", "Amazon Web Services, Inc."]
                rows.append(dict(zip(AWS, row)))
    expected = dict(provider=provider, count=count, comparable=comparable, total=str(sum(by_type)),
                    ai=str(by_type[0]), other=str(by_type[1]+by_type[2]), unknown=str(by_type[3]))
    return rows, expected


def render(headers, rows, cycle):
    header = headers.copy()
    if cycle % 3:
        header = header[cycle:] + header[:cycle]
    if cycle % 4 == 1:
        header.reverse()
    records = rows[::-1] if cycle % 2 else rows[::2] + rows[1::2]
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\r\n" if cycle % 3 else "\n",
                        quoting=csv.QUOTE_ALL if cycle % 5 == 0 else csv.QUOTE_MINIMAL)
    writer.writerow(header)
    writer.writerows([item[k] for k in header] for item in records)
    return stream.getvalue().encode("utf-8-sig" if cycle % 4 == 0 else "utf-8")


def corruptions(provider, rows):
    azure = provider == "Azure"
    header = AZ if azure else AWS
    cost = "costInBillingCurrency" if azure else "lineItem/UnblendedCost"
    ref = "invoiceId" if azure else "bill/InvoiceId"
    currency = "billingCurrency" if azure else "lineItem/CurrencyCode"
    payer = "billingAccountId" if azure else "bill/PayerAccountId"
    service = "meterCategory" if azure else "lineItem/ProductCode"
    start = "billingPeriodStartDate" if azure else "bill/BillingPeriodStartDate"
    end = "billingPeriodEndDate" if azure else "bill/BillingPeriodEndDate"
    period = "date" if azure else "lineItem/UsageStartDate"
    ident = "meterId" if azure else "identity/LineItemId"
    account = "subscriptionId" if azure else "lineItem/UsageAccountId"
    yield "duplicate-heading", header + [cost], rows
    yield "missing-heading", [h for h in header if h != ref], rows
    yield "no-charge", header, []
    yield "copy", header, rows + [rows[3]]
    yield "changed-copy", header, rows + [rows[-3] | {cost: "3101.70"}]
    tests = [("mixed-currency", currency, "CAD"), ("no-currency", currency, ""),
             ("no-account", account, ""), ("no-identifier", ident, ""),
             ("no-invoice", ref, ""), ("different-invoice", ref, "G377"),
             ("no-payer", payer, ""), ("mixed-payer", payer, "900000000000"),
             ("no-service", service, ""), ("start", start, "1999-01-15"),
             ("end", end, "2026-11-01"), ("missing-day", period, ""),
             ("invalid-day", period, "2025-02-29" if azure else "2025-02-29T00:00:00Z"),
             ("outside", period, "2022-07-01" if azure else "2022-07-01T00:00:00Z")]
    for key, value in (("empty", ""), ("grouped", "11,000.25"), ("fractions", "0.0000000000001"),
                       ("currency", "$12"), ("nonfinite", "NaN"), ("infinite", "Infinity"),
                       ("exponent", "1e6"), ("formula", "=2+3"), ("negative", "-12.55")):
        tests.append(("money-" + key, cost, value))
    if azure:
        tests.extend([("missing-profile", "billingProfileId", ""),
                      ("mixed-profile", "billingProfileId", "BP-MISSING"),
                      ("resource-conflict", "ResourceId", "/subscriptions/sub-9/providers/Test/items/33")])
    else:
        tests.extend([("short-payer", payer, "12345"), ("short-account", account, "12"),
                      ("end-instant", "lineItem/UsageEndDate", "2022-07-01T00:00:00Z")])
    for i, (name, column, value) in enumerate(tests):
        changed = rows.copy()
        index = (i*13) % len(rows)
        changed[index] = rows[index] | {column: value}
        yield name, header, changed


def cases():
    for provider, header in (("Azure", AZ), ("AWS", AWS)):
        for cycle in range(len(MONTHS)):
            key = f"{provider}-{cycle:02}-"
            for variant in ("baseline", "no-ai", "all-ai", "unclassified", "same-price",
                            "zero-rows", "subcent", "large", "member", "separate-resources",
                            "two-members", "sparse-member", "missing-edge", "missing-middle",
                            "missing-last", "weekdays-only", "burst", "onboard", "all-gap"):
                rows, answer = make(provider, cycle, variant)
                yield key + variant, render(header, rows, cycle), answer
            source, _ = make(provider, cycle, "baseline")
            for variant, headings, rows in corruptions(provider, source):
                if variant == "no-charge" and cycle != 0:
                    continue
                yield key + variant, render(headings, rows, cycle), None


def digest():
    checksum = sha256()
    for name, data, answer in cases():
        for value in (name.encode(), data, json.dumps(answer, sort_keys=True).encode()):
            checksum.update(len(value).to_bytes(8, "big"))
            checksum.update(value)
    return checksum.hexdigest()


if __name__ == "__main__":
    print(digest())
