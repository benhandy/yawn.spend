"""Read a set as one stream, retaining file coordinates across repeated headers."""
import codecs
import csv
import re
import struct
from hashlib import sha256
import zipfile
import zlib

from evidence.ingest import check
from . import delivery_manifest as manifests
from .delivery_files import CORRUPT, Expansion, Part, select


def records(plan, sources, columns, *, local=False):
    headers = None
    cursor = 2
    expansion = Expansion(local=local)
    expansion.preflight(plan)
    hashes = set()
    for part, expected in plan:
        digest = part.sha()
        check(digest not in hashes, "Two report parts contain the same file. No charges were counted.")
        hashes.add(digest)
        encoding = part.encoding()
        reader = csv.reader(codecs.iterdecode(expansion.lines(part), "utf-8-sig"), strict=True)
        first = next(reader, [])
        if part.member and re.search(r"-[0-9]+[.]csv$", part.member, re.I):
            check(part.name == part.member.rsplit("/", 1)[-1]+".zip",
                  "The ZIP member refers to another partition. Verify the report key.")
        check(first and reader.line_num == 1, "Each part needs its original single-line CSV heading.")
        if headers is None:
            check(columns is None or first == columns, "The CUR headings differ from the manifest columns.")
            headers = first
            yield first
        check(headers == first, "Report columns changed between parts. Choose one report version.")
        start = cursor
        for row in reader:
            check(reader.line_num == cursor - start + 2, "Check wrapped CSV rows in this delivery.")
            yield row
            cursor += 1
        count = cursor - start
        check(count and (expected is None or count == expected),
              "Empty part or row count differs from the manifest. Request a fresh delivery.")
        sources.append(dict(name=part.name, member=part.member, encoding=encoding, digest=digest,
                            size=part.size, expanded=part.expanded, first=start, count=count))


def read(source, name, accumulate, limit, *, pair=False):
    size = source.seek(0, 2)
    check(0 < size <= limit, "Choose one delivery up to 160 MB.")
    try:
        digest = Part("", source, 0, size).sha()
        parts = select(source, size, name, pair=pair)
        files, invoice = separate(parts) if pair else (parts, None)
        for part in files:
            check(part.header() != b"PAR1" and not part.name.lower().endswith(".parquet"),
                  "Parquet needs another reader. Keep the original. For CUR 2.0 request the same complete "
                  "billing scope as a GZIP CSV export with its own manifest.")
            check(not part.name.lower().endswith(".xlsx"),
                  "A workbook cannot establish a native invoice pair. Use Spending for a supported XLSX statement.")
        meta, plan = manifests.plan(files)
        if meta:
            from .full_bill import MAX_ROWS, LOCAL_ROWS
            ceiling = LOCAL_ROWS if pair else MAX_ROWS
            declared = meta.get("rows", sum(count or 0 for _, count in plan))
            check(declared <= ceiling,
                  f"Manifest exceeds {ceiling:,} records. No totals accepted. Keep the full delivery together.")
        sources = []
        columns = meta.pop("columns", None) if meta else None
        native_cur2 = bool(meta and meta.get("format") == "CUR 2.0")
        result = accumulate(records(plan, sources, columns, local=pair), digest, native_cur2=native_cur2)
        manifests.verify(meta, result)
        result.update(sources=sources, manifest=meta)
        if pair:
            from .full_history import require_identity
            require_identity(result)
        if invoice:
            from .full_history import compare_invoice, pairing_limit
            if not result["comparable"]:
                raise ValueError(pairing_limit(result) + " Remove the invoice to review costs alone.")
            try:
                doc = control(invoice[1], result["provider"])
                compare_invoice(result, doc)
            except ValueError as exc:
                raise ValueError(f"{exc} Replace the invoice or remove it to review costs alone.") from None
            result["control"] = dict(doc, filename=invoice[0])
        return result
    except (UnicodeError, csv.Error):
        raise ValueError("Check CSV quoting and UTF-8 encoding.") from None
    except (struct.error, zlib.error, EOFError, zipfile.BadZipFile, NotImplementedError, LookupError, RecursionError):
        raise ValueError(CORRUPT) from None


def invoice_bytes(raw):
    """One exact JSON response, under both transport and expanded invoice limits."""
    check(0 < len(raw) <= 200_000, "Choose an invoice summary up to 200 KB.")
    if not raw.startswith(b"\x1f\x8b"):
        return raw
    decoder = zlib.decompressobj(31)
    try:
        data = decoder.decompress(raw, 200_001)
    except zlib.error:
        raise ValueError(CORRUPT) from None
    check(decoder.eof and not decoder.unused_data and 0 < len(data) <= 200_000,
          "Use one GZIP invoice JSON up to 200 KB after expansion.")
    return data


def control(raw, provider):
    """An invoice remains a second, separately hashed source, even in one upload."""
    from . import azure_invoice, invoice_math, provider_json
    response = invoice_bytes(raw)
    data = provider_json.decode(response)
    if provider == "AWS":
        doc = invoice_math.read(response)
    else:
        check(provider == "Azure", "This cost basis cannot be checked against an invoice.")
        if "value" in data:
            check(set(data) == {"value"} and isinstance(data["value"], list) and len(data["value"]) == 1,
                  "Choose a complete Azure response with one invoice and no continuation.")
            doc = azure_invoice.invoice(data["value"][0], response)
            doc["origin"] = "value[0]"
        else:
            doc = azure_invoice.invoice(data, response)
    if response is not raw:
        doc["gzip_digest"] = sha256(raw).hexdigest()
    return doc


def separate(parts):
    """Identify a single invoice by its document keys. All other files must pass the manifest reader."""
    from .provider_json import decode
    files, invoice, names = [], None, set()
    for part in parts:
        check(part.name.casefold() not in names, "Two files have the same name. Choose one original delivery.")
        names.add(part.name.casefold())
        if part.name.lower().endswith((".json", ".json.gz")) and part.size <= 200_000:
            raw = b"".join(part.blocks())
            obj = decode(invoice_bytes(raw))
            if {"data", "has_more"} <= obj.keys():
                raise ValueError("A paged API result is not an invoice. For OpenAI or Claude, choose "
                                 "a complete ungrouped daily cost response in provider review.")
            if obj.keys() & {"InvoiceSummaries", "properties", "value", "responses"}:
                check(invoice is None, "Choose one invoice and one delivery at a time.")
                invoice = (part.name, raw)
                continue
        files.append(part)
    check(files, "Invoice received without costs. Add its original cost CSV or the manifest and every listed part.")
    return files, invoice
