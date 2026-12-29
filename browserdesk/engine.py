"""In-memory bridge from the isolated browser worker to the existing accounting rules.

Requests contain bytes and choices only. Never accept a previously computed total,
forecast, row number or comparison as input, even when reopening a local file.
"""
from base64 import b64decode
import csv
from io import StringIO
import json
import re

from opportunities import intake
from pilot import finance


def _require(value, message):
    if not value:
        raise finance.Hold(message)


def _payload(item):
    extension, encoded = item["format"], item["data"]
    _require(extension in ("csv", "xlsx", "tsv", "json"), "Choose CSV, TSV, XLSX or JSON.")
    _require(isinstance(encoded, str) and len(encoded) <= 4 * ((finance.MAX_BYTES + 2) // 3),
             "Choose a file up to 1,000,000 bytes.")
    raw = b64decode(encoded, validate=True)
    _require(0 < len(raw) <= finance.MAX_BYTES, "Choose a nonempty file up to 1,000,000 bytes.")
    return raw, extension


def _canonical(header, rows):
    """Preserve row order, quoted cells and exact numeric tokens across the CSV bridge."""
    stream = StringIO()
    writer = csv.writer(stream, lineterminator="\r\n")
    writer.writerow(header)
    for n, row in enumerate(rows, 1):
        _require(n <= finance.MAX_ROWS + 1, finance.LIMIT)
        _require(len(row) == 4 and all(isinstance(x, str) and "\n" not in x and "\r" not in x for x in row),
                 "Use exactly four single-line values per charge.")
        writer.writerow(row)
    return finance.parse(stream.getvalue().encode("utf-8"), "csv")


def _tsv(raw):
    reader = csv.reader(intake.lines(raw.decode("utf-8")), delimiter="\t", strict=True)
    header = next(reader, [])
    _require(reader.line_num == 1 and len(header) == 4, finance.HEADINGS)
    return _canonical(header, intake.records(reader, 4))


class _Number(str):
    """Retain the original JSON decimal spelling. Disallow numeric names and dates."""


def _object(pairs):
    record = dict(pairs)
    _require(len(record) == len(pairs), "A JSON key repeats. Check the original export.")
    return record


def _flat(raw):
    # Cheap upper bounds before allowing the JSON decoder to allocate containers.
    _require(raw.count(b"{") <= finance.MAX_ROWS + 1 and raw.count(b"[") == 1
             and raw.count(b",") <= 4 * (finance.MAX_ROWS + 1), "Choose a flat array of up to 500 charges.")
    records = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_object,
                         parse_int=_Number, parse_float=_Number)
    _require(isinstance(records, list) and records and isinstance(records[0], dict),
             "Choose a JSON array of daily charges.")
    header = list(records[0])
    _require(len(header) == 4 and all(len(k) <= 64 and k.isprintable() for k in header), finance.HEADINGS)
    numeric = {key for key in header if intake.ALIASES.get(intake.header(key)) == "amount"}
    for i, obj in enumerate(records, 1):
        _require(isinstance(obj, dict) and obj.keys() == records[0].keys() and all(
            type(value) is str or (key in numeric and isinstance(value, _Number))
            for key, value in obj.items()), f"JSON item {i} needs the same four fields. Only amounts can be numbers.")
    try:
        bill = _canonical(header, ([obj[k] for k in header] for obj in records))
    except finance.Hold as error:
        hint = re.sub(r"Row (\d+) \(line \d+ including the header\)", r"JSON item \1", str(error))
        hint = re.sub(r"[Rr]ow (\d+)", lambda m: f"JSON item {int(m[1]) - 1}", hint)
        raise finance.Hold(hint) from None
    # The array contains no physical header. Cite one-based item positions.
    for row in bill["rows"]:
        row["number"] -= 1
    if bill["checked"]:
        bill["control"] -= 1
    return bill


def _parse(item):
    raw, extension = _payload(item)
    if extension == "tsv":
        bill = _tsv(raw)
    elif extension == "json":
        bill = _flat(raw)
    else:
        bill = finance.parse(raw, extension)
    return dict(bill, format=extension.upper(), profile="Daily charges", cycleEnd="")


def _review(request):
    files = request["files"]
    _require(isinstance(files, list) and 1 <= len(files) <= 2, "Choose one or two billing exports.")
    bills = sorted(map(_parse, files), key=lambda bill: bill["start"])
    latest = bills[-1]
    needs_scope = len(bills) == 2 and request.get("sameScope") is not True
    if len(bills) == 2:
        first = bills[0]
        _require(first["currency"] == latest["currency"], "Choose two exports in the same currency.")
        _require(first["end"] < latest["start"], "Choose different periods. Dates cannot overlap.")
        _require(len({r["date"] for r in first["rows"]}) == len({r["date"] for r in latest["rows"]}),
                 "Choose two periods with the same number of calendar days.")
    analysis = finance.review(latest, bills[0] if len(bills) == 2 and not needs_scope else None, include_match=True)
    return dict(bills=bills, analysis=analysis, needsScope=needs_scope)


def dispatch(request):
    """Only return fixed recovery advice or results built from checked rows."""
    try:
        _require(request["op"] == "review", "Choose a billing review.")
        return dict(ok=True, **_review(request))
    except (finance.Hold, intake.Invalid) as error:
        return dict(ok=False, error=str(error))
    except (UnicodeError, csv.Error):
        return dict(ok=False, error="Check the UTF-8 encoding, columns and quotation marks.")
    except (ValueError, KeyError, TypeError, IndexError, OverflowError, RecursionError):
        return dict(ok=False, error="Check the source format and choose a complete, unmodified export.")
