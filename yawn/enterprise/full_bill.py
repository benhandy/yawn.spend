"""Read a USD cost delivery as reported. No daily budget or coverage inference."""
from array import array
import base64
from hashlib import sha256
import io
import json
import zlib

from evidence.ingest import check, display as standard_display
from .evidence_index import PostingIds, SortedRecords
from . import cur2, ea_cost, azure_invoice as az, native_cost as cur, service_rules as rules

MAX_FILE = 160_000_000
MAX_ROWS = 100_000
LOCAL_ROWS = 1_000_000
MAX_INDEX = 8_000_000
CATEGORIES = ("ai", "other", "unknown", "exception")


def layout(headers, *, native_cur2=False):
    check(0 < len(headers) <= 256 and all(h.strip() == h and h for h in headers)
          and len(set(h.lower() for h in headers)) == len(headers),
          "Blank or duplicate heading. Request one original export.")
    if native_cur2:
        check(cur2.REQUIRED.keys() <= set(headers) <= cur2.FIELDS.keys(),
              "Check the CUR 2.0 manifest and original headings.")
        return "AWS", [cur2.FIELDS[name] for name in headers], cur2.decode
    check("line_item_unblended_cost" not in headers,
          "CUR 2.0 needs the original Data Exports manifest and all listed GZIP CSV files.")
    if set(cur.CUR) <= set(headers):
        check("bill/InvoiceId" in headers and set(headers) <= set(cur.CUR) | cur.CUR_META,
              "Request finalized legacy CUR with bill/InvoiceId. Unmapped columns need review.")
        return "AWS", headers, rules.aws
    if {"InvoiceDetailId", "InvoiceIssuerName", "BilledCost"} <= set(headers):
        raise ValueError("FOCUS invoice references need separate line checks. Keep both Cost and Usage "
                         "and Invoice Detail files for the local FOCUS checker. No monthly close was recorded.")
    headers = [h.lower() for h in headers]
    if ({"billing_account_id", "cost_type", "cost"} <= set(headers) or
            {"billing account id", "cost type"} <= set(headers)):
        raise ValueError("Google Cloud billing needs separate review. Preserve the full invoice month, "
                         "all credits, tax and adjustment rows. This close supports Azure and AWS only.")
    if set(headers) == ea_cost.HEADERS:
        return ea_cost.PROVIDER, headers, ea_cost.decode
    if len(az.REQUIRED.intersection(headers)) >= 5:
        missing = sorted(az.REQUIRED.difference(headers))
        check(not missing, "Azure actual cost fields missing · " + ", ".join(missing) +
              ". Download the full MCA ActualCost export without editing its headers.")
        check(set(headers) <= az.REQUIRED | az.EMPTY | az.OPTIONAL,
              "This Azure layout includes unsupported columns. Keep them intact and check the export version.")
    check(az.REQUIRED <= set(headers) <= az.REQUIRED | az.EMPTY | az.OPTIONAL,
          "Choose an Azure MCA actual cost CSV or finalized AWS legacy CUR. "
          "Keep all columns intact. Legacy EA requires the full Cost layout. Use single-service review for supported FOCUS data.")
    return "Azure", headers, rules.azure


def read(raw):
    return stream(io.BytesIO(raw))


def stream(source, name="report.csv", *, local=False):
    from . import delivery
    def collect(rows, digest, *, native_cur2=False):
        return accumulate(rows, digest, local=local, native_cur2=native_cur2)
    return delivery.read(source, name, collect, MAX_FILE, pair=local)


def interval_review(spans):
    """Union by account, service and UTC day. Concurrent usage can be legitimate."""
    gaps = overlaps = 0
    first = None
    for intervals in spans.values():
        through = 0
        for packed in sorted(intervals):
            times, number = divmod(packed, 1 << 24)
            start, end = divmod(times, 1 << 17)
            if start > through:
                gaps += 1
                first = first or number
            overlaps += int(start < through)
            through = max(end, through)
        if through < 86400:
            gaps += 1
            first = first or number
    return dict(interval_gaps=gaps, interval_row=first, overlapping_rows=overlaps)


def seconds(instant):
    return int(instant[11:13])*3600 + int(instant[14:16])*60 + int(instant[17:19])


def accumulate(reader, digest, *, local=False, native_cur2=False):
    max_rows, max_index = (LOCAL_ROWS, 28_000_000) if local else (MAX_ROWS, MAX_INDEX)
    provider, headers, decode = layout(next(reader, []), native_cur2=native_cur2)
    ea = provider == ea_cost.PROVIDER
    display = ea_cost.display if ea else standard_display
    seen, resources, groups, coverage = PostingIds(), {}, {}, {}
    buckets = dict.fromkeys(CATEGORIES, 0)
    daily_ai = {}
    gross = count = index_size = 0
    fingerprints, positions = SortedRecords(32), SortedRecords(32)
    pages, block = [], []
    scope = None
    export_version = None
    spans = {}
    multi = False
    measured_rows = 0
    namespace_conflict = None

    def flush():
        nonlocal index_size
        page = base64.b64encode(zlib.compress(json.dumps(block, separators=(",", ":")).encode(), 3))
        index_size += len(page)
        check(index_size <= max_index, f"The evidence index exceeds {max_index // 1_000_000} MB. No partial result was saved.")
        pages.append(page.decode())
        block.clear()

    for n, cells in enumerate(reader, 2):
        check(n <= max_rows+1, f"More than {max_rows:,} records. No partial totals were accepted.")
        check(len(cells) == len(headers), f"Check columns or wrapped text at row {n}.")
        try:
            fields = dict(zip(headers, cells))
            identity, account, service, meter, day, kind, value, key, resource = decode(fields, n)
            measurement = None
            if provider == "Azure" and service in rules.DIRECT["Azure"]:
                if namespace_conflict is None and not az.ai_namespace(resource, fields.get("consumedservice")):
                    namespace_conflict = n
                if kind == "Usage":
                    measurement = az.measured(fields, value)
        except ValueError as exc:
            raise ValueError(f"Row {n} · {exc}") from None
        if scope is None:
            scope = identity
            export_version = fields.get("x-ReportVersion")
        if provider == "AWS":
            check(fields.get("x-ReportVersion") == export_version,
                  f"Row {n} belongs to a different AWS report version. Request one complete delivery.")
        if scope != identity:
            fields_changed = [label for label, left, right in zip(
                ("billing account", "billing profile", "invoice ID", "period start", "period end", "issuer"),
                scope, identity) if left != right]
            raise ValueError(f"Row {n} changes the {', '.join(fields_changed)}. Select a single billing scope.")
        if provider != "AWS":
            check(key not in resources or resource and resources[key],
                  f"Ambiguous repeated meter on row {n}. Check the resource IDs.")
            resources[key] = bool(resource)
            # Drop full resource paths immediately. Any digest collision holds both rows.
            key = sha256(("\0".join(key) + "\0" + resource).encode()).digest()
        else:
            key = sha256(key.encode()).digest()
            if account != scope[0]:
                multi = True
        seen.add(key, n)
        category = ea_cost.classify(service, kind) if ea else rules.classification(provider, service, kind)
        label = (account, service, kind, category)
        if label not in groups:
            check(len(groups) < 1000, "More than 1,000 billing groups. No partial results saved.")
            groups[label] = [len(groups), 0, 0, n, 0]
        group = groups[label]
        group[1] += 1
        group[2] += value
        group[4] |= 1 << len(pages)
        if category == "ai":
            series = daily_ai.setdefault(group[0], {})
            series[day] = series.get(day, 0) + value
        if kind == "Usage":
            unit = (account, service, meter if provider != "AWS" else "")
            coverage[unit] = coverage.get(unit, 0) | (1 << (day-1))
            if provider == "AWS":
                start = seconds(fields["lineItem/UsageStartDate"])
                end = seconds(fields["lineItem/UsageEndDate"]) or 86400
                # 17 bits per second-of-day (including 86,400), 24 for the CSV row.
                slot = (group[0], day)
                if slot not in spans:
                    spans[slot] = array("Q")
                spans[slot].append((((start << 17) + end) << 24) + n)
        count += 1
        gross += value
        buckets[category] += value
        amount = display(value)
        # Resource paths can contain customer names. Retain a fingerprint instead.
        tag = sha256(resource.encode()).hexdigest() if resource else ""
        block.append([n, group[0], day, meter, tag, amount])
        # Append optional evidence only. Charge identities and duplicate checks
        # must remain stable when an export adds pricing columns.
        if measurement:
            block[-1].append(measurement)
            measured_rows += 1
        elif provider == "AWS":
            # Preserve the exact interval in addition to the original line ID.
            # Avoid changing the charge fingerprint of pre-upgrade deliveries.
            block[-1].append({"interval": [fields["lineItem/UsageStartDate"], fields["lineItem/UsageEndDate"]]})
        # AWS line IDs are unique within a delivery, not stable across reissues.
        position = [label, day, meter if provider != "AWS" else "", tag]
        positions.append(sha256(json.dumps(position).encode()).digest())
        fingerprints.append(sha256(json.dumps(position + [amount]).encode()).digest())
        if len(block) == 250:
            flush()
    check(count, "No charge rows were found.")
    if block:
        flush()
    seen.verify()
    del seen, resources
    windows = interval_review(spans)
    del spans
    check(ea or abs(gross) < 10**32 and all(abs(v) < 10**32 for v in buckets.values())
          and all(abs(group[2]) < 10**32 for group in groups.values()),
          "The aggregate exceeds the financial review limit.")
    payer, profile, ref, start, end, seller = scope
    full = (1 << int(end[-2:])) - 1
    gaps = sum(mask != full for mask in coverage.values())
    missing_days = sorted({i+1 for mask in coverage.values() if mask != full
                           for i in range(full.bit_length()) if not (mask & (1 << i))})
    lines = [dict(account=k[0], service=k[1], kind=k[2], category=k[3], index=v[0], first=v[3], count=v[1],
                  blocks=hex(v[4]), amount=display(v[2])) for k, v in groups.items()]
    if not gaps and not multi and not ea:
        for index, series in daily_ai.items():
            step = daily_step(series, int(end[-2:]))
            if step:
                lines[index]["step"] = step
    check(sum(buckets.values()) == gross == sum(g[2] for g in groups.values()) and
          sum(g[1] for g in groups.values()) == count, "Source controls failed.")
    exceptions = sum(g["count"] for g in lines if g["category"] == "exception")
    def digest_scope(parts):
        return sha256(json.dumps(sorted(parts)).encode()).hexdigest()
    scopes = positions.digest()
    version = ea_cost.VERSION if ea else rules.VERSION
    if native_cur2:
        version += "-cur2-v1"
    return dict(measured_rows=measured_rows, namespace_conflict=namespace_conflict, meters=digest_scope(coverage), coverage=scopes + digest_scope(coverage.items()),
                provider=provider, ref=ref, payer=payer, profile=profile, seller=seller, start=start, end=end,
                count=count, total=display(gross), groups=lines, digest=digest, pages=pages,
                fingerprint=fingerprints.digest(), version=version,
                gaps=gaps, missing_days=missing_days, multi=multi, exceptions=exceptions, comparable=not (ea or gaps or exceptions or multi or windows["interval_gaps"]),
                **windows,
                **{k: display(v) for k, v in buckets.items()})


def daily_step(series, days):
    """Surface one sustained change between two constant daily amounts, never a rate."""
    if set(series) != set(range(1, days+1)):
        return
    changes = [i for i in range(2, days+1) if series[i] != series[i-1]]
    if len(changes) == 1 and 4 <= changes[0] <= days-2:
        return dict(day=changes[0], before=standard_display(series[1]), after=standard_display(series[days]))
