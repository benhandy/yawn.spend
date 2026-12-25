"""Read a single USD cost file as reported. No daily budget or coverage inference."""
import base64
import csv
from hashlib import sha256
import io
import json
import zlib

from evidence.ingest import check, display
from . import azure_invoice as az, native_cost as cur, service_rules as rules

MAX_FILE = 160_000_000
MAX_ROWS = 100_000
MAX_INDEX = 8_000_000
CATEGORIES = ("ai", "other", "unknown", "exception")


def layout(headers):
    check(0 < len(headers) <= 256 and all(h.strip() == h and h for h in headers)
          and len(set(h.lower() for h in headers)) == len(headers),
          "Blank or duplicate heading. Request one original export.")
    if set(cur.CUR) <= set(headers):
        check("bill/InvoiceId" in headers and set(headers) <= set(cur.CUR) | cur.CUR_META,
              "Request finalized legacy CUR with bill/InvoiceId. Unmapped columns need review.")
        return "AWS", headers, rules.aws
    headers = [h.lower() for h in headers]
    check(az.REQUIRED <= set(headers) <= az.REQUIRED | az.EMPTY | az.OPTIONAL,
          "Choose an Azure MCA actual cost CSV or finalized AWS legacy CUR. "
          "Keep all columns intact. Enterprise Agreement and FOCUS have different controls.")
    return "Azure", headers, rules.azure


def read(raw):
    return stream(io.BytesIO(raw))


def stream(source):
    digest = sha256()
    size = 0
    while chunk := source.read(131072):
        size += len(chunk)
        check(size <= MAX_FILE, "Choose one file up to 160 MB.")
        digest.update(chunk)
    source.seek(0)
    try:
        reader = csv.reader(io.TextIOWrapper(source, encoding="utf-8-sig", newline=""), strict=True)
        return accumulate(reader, digest.hexdigest())
    except (UnicodeError, csv.Error):
        raise ValueError("Check CSV quoting and UTF-8 encoding.") from None


def accumulate(reader, digest):
    provider, headers, decode = layout(next(reader, []))
    seen, resources, groups, coverage = set(), {}, {}, {}
    buckets = dict.fromkeys(CATEGORIES, 0)
    gross = count = index_size = 0
    fingerprints, positions, pages, block = [], [], [], []
    scope = None
    multi = False

    def flush():
        nonlocal index_size
        page = base64.b64encode(zlib.compress(json.dumps(block, separators=(",", ":")).encode(), 3))
        index_size += len(page)
        check(index_size <= MAX_INDEX, "The evidence index exceeds 8 MB. No partial result was saved.")
        pages.append(page.decode())
        block.clear()

    for n, cells in enumerate(reader, 2):
        check(n <= MAX_ROWS+1, "More than 100,000 records. No partial totals were accepted.")
        check(n == reader.line_num and len(cells) == len(headers), f"Check columns or wrapped text at row {n}.")
        try:
            identity, account, service, meter, day, kind, value, key, resource = decode(dict(zip(headers, cells)), n)
        except ValueError as exc:
            raise ValueError(f"Row {n} · {exc}") from None
        if scope is None:
            scope = identity
        check(scope == identity, f"Row {n} changes the invoice, month, billing account, profile or issuer.")
        if provider == "Azure":
            check(key not in resources or resource and resources[key],
                  f"Ambiguous repeated meter on row {n}. Check the resource IDs.")
            resources[key] = bool(resource)
            key = (key, resource)
        elif account != scope[0]:
            multi = True
        check(key not in seen, f"Possible duplicate at row {n}. Compare the source references.")
        seen.add(key)
        category = rules.classification(provider, service, kind)
        label = (account, service, kind, category)
        if label not in groups:
            check(len(groups) < 1000, "More than 1,000 billing groups. No partial results saved.")
            groups[label] = [len(groups), 0, 0, n]
        group = groups[label]
        group[1] += 1
        group[2] += value
        if kind == "Usage":
            unit = (account, service, meter if provider == "Azure" else "")
            coverage[unit] = coverage.get(unit, 0) | (1 << (day-1))
        count += 1
        gross += value
        buckets[category] += value
        amount = display(value)
        # Resource paths can contain customer names. Retain a fingerprint instead.
        tag = sha256(resource.encode()).hexdigest() if resource else ""
        block.append([n, group[0], day, meter, tag, amount])
        # AWS line IDs are unique within a delivery, not stable across reissues.
        position = [label, day, meter if provider == "Azure" else "", tag]
        positions.append(sha256(json.dumps(position).encode()).digest())
        fingerprints.append(sha256(json.dumps(position + [amount]).encode()).digest())
        if len(block) == 250:
            flush()
    check(count, "No charge rows were found.")
    if block:
        flush()
    payer, profile, ref, start, end, seller = scope
    full = (1 << int(end[-2:])) - 1
    gaps = sum(mask != full for mask in coverage.values())
    lines = [dict(account=k[0], service=k[1], kind=k[2], category=k[3], index=v[0], first=v[3], count=v[1],
                  amount=display(v[2])) for k, v in groups.items()]
    check(sum(buckets.values()) == gross == sum(g[2] for g in groups.values()) and
          sum(g[1] for g in groups.values()) == count, "Source controls failed.")
    exceptions = sum(g["count"] for g in lines if g["category"] == "exception")
    def digest_scope(parts):
        return sha256(json.dumps(sorted(parts)).encode()).hexdigest()
    scopes = sha256(b"".join(sorted(positions))).hexdigest()
    return dict(meters=digest_scope(coverage), coverage=scopes + digest_scope(coverage.items()),
                provider=provider, ref=ref, payer=payer, profile=profile, seller=seller, start=start, end=end,
                count=count, total=display(gross), groups=lines, digest=digest, pages=pages,
                fingerprint=sha256(b"".join(sorted(fingerprints))).hexdigest(), version=rules.VERSION,
                gaps=gaps, multi=multi, exceptions=exceptions, comparable=not (gaps or exceptions or multi),
                **{k: display(v) for k, v in buckets.items()})
