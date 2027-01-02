"""Fictional delivery schedules and exact answers, independent of the application."""
import csv
import gzip
import io
import json
import zipfile
from calendar import monthrange
from datetime import date, timedelta
from hashlib import sha256

AZ = """invoiceId billingAccountId billingProfileId billingPeriodStartDate billingPeriodEndDate
date subscriptionId meterId meterCategory publisherType chargeType billingCurrency
pricingModel costInBillingCurrency ResourceId ResourceGroupName meterName provider""".split()
CUR = """identity/LineItemId bill/PayerAccountId bill/BillingPeriodStartDate bill/BillingPeriodEndDate
lineItem/UsageAccountId lineItem/ProductCode lineItem/LineItemType lineItem/UsageStartDate
lineItem/UsageEndDate lineItem/CurrencyCode lineItem/UnblendedCost bill/InvoiceId
bill/BillingEntity bill/InvoicingEntity""".split()
MONTHS = ("2023-02", "2023-12", "2024-02", "2024-04", "2024-07", "2025-03", "2025-06", "2025-11")
PROFILES = ("base", "corrected", "infrastructure", "unresolved", "mixed-accounts",
            "intermittent", "postings", "precise", "rollout")
MODES = ("csv", "gzip", "zip", "manifest-gzip", "manifest-native")
DAY = timedelta(days=1)
UNIT = 10**12


def amount(ticks):
    dollars, fraction = divmod(abs(ticks), UNIT)
    return ("-" if ticks < 0 else "") + f"{dollars}.{fraction:012d}".rstrip("0").rstrip(".")


def schedule(azure, cycle, profile, days):
    """Plan service, type, accounting bucket, account, day offsets and trillionths per event."""
    direct, storage, compute, ambiguous = (
        ("Azure OpenAI", "Storage", "Virtual Machines", "OpenAI Proxy")
        if azure else ("AmazonBedrock", "AmazonS3", "AmazonEC2", "AmazonBedrockReports")
    )
    all_days = range(days)
    selected = all_days
    if profile == "intermittent":
        selected = [n for n in all_days if (n + cycle) % 5]
    if profile == "rollout":
        selected = range(days // 2, days)
    price = (785 + 53 * cycle) * UNIT + (3 + cycle) * UNIT // 100
    if profile == "precise":
        price = 90071992547 * UNIT + 91 + cycle
    if profile not in ("infrastructure", "unresolved"):
        # Only the final observed day changes on reissue.
        yield direct, "Usage", "ai", 0, selected[:-1], price
        yield direct, "Usage", "ai", 0, selected[-1:], price + (UNIT // 8 if profile == "corrected" else 0)
    if profile != "unresolved":
        yield storage, "Usage", "other", 0, all_days, (cycle + 1) * UNIT // 25
        yield compute, "Usage", "other", 0, all_days, (cycle + 11) * UNIT
    if profile != "infrastructure":
        yield ambiguous, "Usage", "unknown", 0, all_days, (cycle + 19) * UNIT // 4
    if profile == "mixed-accounts":
        yield direct, "Usage", "ai", 1, all_days, price
        yield storage, "Usage", "other", 2, all_days, 0
    if profile == "postings":
        yield direct, "Refund", "exception", 0, [days - 1], -3 * UNIT // 8
        if not azure:
            yield storage, "Credit", "exception", 0, [0], -17 * UNIT // 100


def make(provider, cycle, profile):
    azure = provider == "Azure"
    first = date.fromisoformat(MONTHS[cycle] + "-01")
    days = monthrange(first.year, first.month)[1]
    end = first + days * DAY
    account = f"SPRING-{cycle}" if azure else str(310000000000 + cycle)
    invoice = f"812{first:%Y%m}"
    plans = list(schedule(azure, cycle, profile, days))
    values = dict(ai=0, unknown=0, other=0, exception=0)
    count = 0
    for _, _, bucket, _, offsets, rate in plans:
        values[bucket] += len(offsets) * rate
        count += len(offsets)
    comparable = profile not in ("intermittent", "rollout", "postings")
    if not azure and profile == "mixed-accounts":
        comparable = False
    expected = dict(provider=provider, count=count, comparable=comparable, total=amount(sum(values.values())),
                    **{key: amount(value) for key, value in values.items()})
    fields = AZ if azure else CUR
    fmt = "%m/%d/%Y" if cycle % 2 else "%Y-%m-%d"
    rows = []
    for service, kind, bucket, member, offsets, rate in plans:
        for offset in offsets:
            day = first + DAY * offset
            if azure:
                sub = f"SUB-{10 + member}"
                meter = "M-" + service.replace(" ", "") + "-" + kind
                arm = f"/subscriptions/{sub}/resourceGroups/west/providers/Fictional.Resources/items/{meter}"
                row = [f"G{invoice}", account, f"BP-{cycle}", first.strftime(fmt), (end-DAY).strftime(fmt),
                       day.strftime(fmt), sub, meter, service, "Microsoft", kind, "USD", "OnDemand",
                       amount(rate), arm, "west", "Batch, AI credits", "Azure"]
            else:
                row = [f"bill-{cycle}-item-{len(rows)}", account, f"{first}T00:00:00Z", f"{end}T00:00:00Z",
                       str(int(account) + member), service, kind, f"{day}T00:00:00Z", f"{day+DAY}T00:00:00Z",
                       "USD", amount(rate), invoice, "AWS", "Amazon Web Services, Inc."]
            rows.append(dict(zip(fields, row)))
    if cycle % 3 == 1:
        rows.reverse()
    elif cycle % 3 == 2:
        rows.sort(key=lambda r: r["date" if azure else "lineItem/UsageStartDate"])
    return first, end, account, fields[cycle:] + fields[:cycle], rows, expected


def csv_bytes(fields, rows, cycle):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fields, quoting=csv.QUOTE_ALL if cycle % 3 == 2 else csv.QUOTE_MINIMAL,
                            lineterminator="\r\n" if cycle % 2 else "\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8-sig" if cycle in (1, 4, 7) else "utf-8")


def gz(data):
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buf, mtime=0, compresslevel=6) as stream:
        stream.write(data)
    return buf.getvalue()


def archive(members, stored=False):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in members.items():
            entry = zipfile.ZipInfo(name, (2025, 12, 12, 10, 0, 0))
            entry.create_system = 3
            z.writestr(entry, data, zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED)
    return buf.getvalue()


def azure_manifest(first, end, account, files, counts, compressed):
    run = f"5143ed52-624a-405b-ae93-{first:%Y%m%d}8710"
    root = f"ledger/actual/{first:%Y%m%d}-{end-DAY:%Y%m%d}/{run}"
    blobs = [dict(blobName=f"{root}/{name}", byteCount=len(data), dataRowCount=n)
             for (name, data), n in zip(files.items(), counts)]
    scope = f"/providers/Microsoft.Billing/billingAccounts/{account}/providers/Microsoft.CostManagement"
    return dict(
        manifestVersion="2024-04-01", byteCount=sum(map(len, files.values())),
        dataRowCount=sum(counts), blobCount=len(files), blobs=blobs,
        exportConfig=dict(exportName="actual", resourceId=scope + "/exports/actual", dataVersion="2023-05-01",
                          apiVersion="2024-04-01", type="ActualCost", timeFrame="Custom", granularity="Daily"),
        deliveryConfig=dict(partitionData=True, dataOverwriteBehavior="OverwritePreviousReport",
                            fileFormat="Csv", compressionMode="Gzip" if compressed else "None",
                            containerUri="/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/"
                                         "reports/providers/Microsoft.Storage/storageAccounts/example",
                            rootFolderPath="ledger"),
        runInfo=dict(executionType="OnDemand", submittedTime=f"{end+DAY}T08:12:22.7500000Z", runId=run,
                     startDate=f"{first}T00:00:00Z", endDate=f"{end-DAY}T00:00:00Z"),
    )


def aws_manifest(first, end, account, files, fields, compressed):
    assembly = f"{first:%Y%m%d}-109f-4cc5-ba4f-611150db21dd"
    root = f"finance/monthly/{first:%Y%m%d}-{end:%Y%m%d}/{assembly}"
    return dict(assemblyId=assembly, payerAccountId=account, reportName="monthly",
                billingPeriod=dict(start=f"{first:%Y%m%d}T000000.000Z", end=f"{end:%Y%m%d}T000000.000Z"),
                compression="GZIP" if compressed else "ZIP", contentType="text/csv", charset="UTF-8",
                reportKeys=[f"{root}/{name}" for name in files], bucket="fictional-reports",
                columns=[dict(category=h.split("/")[0], name=h.split("/")[1]) for h in fields])


def deliver(provider, cycle, mode, source):
    first, end, account, fields, rows, _ = source
    if mode in ("csv", "gzip", "zip"):
        raw = csv_bytes(fields, rows, cycle)
        if mode == "csv":
            return {"monthly.csv": raw}
        if mode == "gzip":
            return {"monthly.csv.gz": gz(raw)}
        member = "reports/usage.csv" if cycle % 2 else "usage.csv"
        return {"monthly.zip": archive({member: raw}, stored=cycle in (2, 5))}
    azure = provider == "Azure"
    compressed = mode == "manifest-gzip"
    parts = 2 + cycle % 4
    counts, files = [], {}
    for i in range(parts):
        block = rows[i::parts] if cycle % 2 else rows[i*len(rows)//parts:(i+1)*len(rows)//parts]
        counts.append(len(block))
        raw = csv_bytes(fields, block, cycle)
        name = f"part{i}.csv" if azure else f"monthly-{i+1:05}.csv"
        if compressed:
            files[name + ".gz"] = gz(raw)
        elif azure:
            files[name] = raw
        else:
            files[name + ".zip"] = archive({name: raw})
    if azure:
        manifest = azure_manifest(first, end, account, files, counts, compressed)
        manifest_name = "manifest.json"
    else:
        manifest = aws_manifest(first, end, account, files, fields, compressed)
        manifest_name = "monthly-Manifest.json"
    # Neither the position of the manifest nor the order of parts is authoritative.
    ordered = list(files.items())[::-1]
    ordered.insert(cycle % (parts + 1), (manifest_name, json.dumps(manifest).encode()))
    return dict(ordered)


def financial_holds(provider, cycle, mode, source):
    first, end, account, fields, rows, _ = source
    azure = provider == "Azure"
    value = "costInBillingCurrency" if azure else "lineItem/UnblendedCost"
    options = [
        ("mixed-fx", "billingCurrency" if azure else "lineItem/CurrencyCode", "EUR"),
        ("invoice-split", "invoiceId" if azure else "bill/InvoiceId", "551320066"),
        ("payer-split", "billingAccountId" if azure else "bill/PayerAccountId", "819426358110"),
        ("overlap", "billingPeriodStartDate" if azure else "bill/BillingPeriodStartDate",
         "2023-01-01" if azure else "2023-01-01T00:00:00Z"),
        ("missing-date", "date" if azure else "lineItem/UsageStartDate", ""),
        ("ambiguous-amount", value, "1,28"),
        ("negative-usage", value, "-12.65"),
        ("blank-amount", value, ""),
        ("adjustment", "chargeType" if azure else "lineItem/LineItemType", "UnallocatedAdjustment"),
        ("lost-id", "meterId" if azure else "identity/LineItemId", ""),
        ("unknown-charge", "unassignedCostUSD" if azure else "lineItem/UnassignedCostUSD", "173.51"),
        ("amount-conflict", value.upper(), "123.45"),
    ]
    choices = [options[(cycle + MODES.index(mode) + i) % len(options)] for i in (0, 4, 8)]
    for i, (label, key, bad) in enumerate(choices):
        changed = rows.copy()
        at = len(rows) - 1 - (cycle + i) % 8
        changed[at] = rows[at] | {key: bad}
        headings = fields if key in fields else fields + [key]
        yield label, deliver(provider, cycle, mode, (first, end, account, headings, changed, None))
    at = 1 if cycle % 2 and len(rows) % (2 + cycle % 4) == 0 else 0
    duplicate = rows[at] | ({value: "212.40"} if cycle % 2 else {})
    # Different partitions, same identity, sometimes at a different price.
    yield "duplicate-charge", deliver(provider, cycle, mode, (*source[:4], rows + [duplicate], None))


def manifest_holds(provider, files):
    manifest_name = next(k for k in files if k.endswith(".json"))
    parts = sorted(k for k in files if k != manifest_name)
    m = json.loads(files[manifest_name])
    first, last = parts[0], parts[-1]
    yield "missing", {k: v for k, v in files.items() if k != last}
    yield "no-control", {k: v for k, v in files.items() if k != manifest_name}
    yield "extra", files | {"memo.txt": b"Additional charges are attached"}
    yield "repeated", files | {last: files[first]}
    yield "wrong-part", {("replacement-" + k if k == first else k): v for k, v in files.items()}
    yield "truncated", files | {last: files[last][:-7]}
    yield "invalid-json", files | {manifest_name: files[manifest_name][:-1]}
    azure = provider == "Azure"
    if azure:
        blobs = m["blobs"]
        new_id = "dc7d8a10-110a-4892-b300-110004795fd2"
        revision = json.loads(json.dumps(m).replace(m["runInfo"]["runId"], new_id))
        scope = m["exportConfig"]["resourceId"].replace("SPRING-", "AUTUMN-")
        compression = "None" if first.endswith(".gz") else "Gzip"
        changes = {
            "bad-account": {"exportConfig": m["exportConfig"] | {"resourceId": scope}},
            "bad-compression": {"deliveryConfig": m["deliveryConfig"] | {"compressionMode": compression}},
            "run-missing": {"runInfo": m["runInfo"] | {"runId": ""}},
            "bad-period": {"runInfo": m["runInfo"] | {"endDate": "2022-01-31T00:00:00Z"}},
            "bad-type": {"exportConfig": m["exportConfig"] | {"type": "AmortizedCost"}},
            "bad-version": {"manifestVersion": "2019-01-01"},
            "bad-rows": {"dataRowCount": m["dataRowCount"] + 1},
            "bad-bytes": {"byteCount": m["byteCount"] - 1},
            "bad-count": {"blobCount": len(parts) + 1},
            "repeat-key": {"blobs": blobs[:-1] + [blobs[0]]},
            "swapped-counts": {"blobs": [blobs[0] | {"dataRowCount": blobs[0]["dataRowCount"] + 1},
                                         blobs[1] | {"dataRowCount": blobs[1]["dataRowCount"] - 1}] + blobs[2:]},
        }
    else:
        keys = m["reportKeys"]
        new_id = "229bb32b-885a-452b-ac21-d6632aab239e"
        revision = m | {"assemblyId": new_id, "reportKeys": [k.replace(m["assemblyId"], new_id) for k in keys]}
        changes = {
            "bad-compression": {"compression": "ZIP" if first.endswith(".gz") else "GZIP"},
            "wrong-report": {"reportKeys": keys[:-1] + [keys[-1].replace("/monthly/", "/quarterly/")]},
            "run-missing": {"assemblyId": ""},
            "bad-period": {"billingPeriod": m["billingPeriod"] | {"end": "20220101T000000.000Z"}},
            "bad-payer": {"payerAccountId": "911000000000"},
            "bad-format": {"compression": "PARQUET"},
            "no-name": {"reportName": ""},
            "no-keys": {"reportKeys": []},
            "repeat-key": {"reportKeys": keys[:-1] + [keys[0]]},
            "split-version": {"reportKeys": keys[:-1] + [keys[-1].replace(m["assemblyId"], revision["assemblyId"])]},
            "extra-key": {"reportKeys": keys + [keys[-1].replace("monthly-", "monthly-001")]},
        }
    yield "mixed-revisions", files | {"revised-Manifest.json": json.dumps(revision).encode()}
    for label, fragment in changes.items():
        yield label, files | {manifest_name: json.dumps(m | fragment).encode()}


def cases():
    for provider in ("Azure", "AWS"):
        for cycle, month in enumerate(MONTHS):
            baseline = make(provider, cycle, "base")
            prefix = f"{provider}-{month}-"
            for mode in MODES:
                for profile in PROFILES:
                    source = baseline if profile == "base" else make(provider, cycle, profile)
                    yield prefix + mode + "-" + profile, deliver(provider, cycle, mode, source), source[-1]
                for name, files in financial_holds(provider, cycle, mode, baseline):
                    yield prefix + mode + "-" + name, files, None
                if mode.startswith("manifest"):
                    for name, files in manifest_holds(provider, deliver(provider, cycle, mode, baseline)):
                        yield prefix + mode + "-" + name, files, None
            raw = csv_bytes(baseline[3], baseline[4], cycle)
            for label, members in (
                ("unlisted", {"raw.csv": raw, "notes.txt": b"Check posting 12"}),
                ("two-reports", {"one.csv": raw, "two.csv": raw}),
                ("nested", {"raw.csv.gz": gz(raw)}),
            ):
                yield prefix + "zip-" + label, {"monthly.zip": archive(members)}, None
            yield prefix + "gzip-incomplete", {"monthly.csv.gz": gz(raw)[:-4]}, None
            yield prefix + "zip-incomplete", {"monthly.zip": archive({"raw.csv": raw})[:-17]}, None


def digest():
    h = sha256()
    for case_id, files, answer in cases():
        for value in (case_id.encode(), json.dumps(answer, sort_keys=True).encode(), str(len(files)).encode()):
            h.update(len(value).to_bytes(8, "big") + value)
        for name, content in files.items():
            for value in (name.encode(), content):
                h.update(len(value).to_bytes(8, "big") + value)
    return h.hexdigest()


if __name__ == "__main__":
    print(digest())
