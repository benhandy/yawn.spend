"""In-memory bridge from the isolated browser worker to the existing accounting rules.

Requests contain bytes and choices only. Never accept a previously computed total,
forecast, row number or comparison as input, even when reopening a local file.
"""
from base64 import b64decode
import csv
from dataclasses import dataclass
from io import BytesIO, StringIO
import json
import re
from zipfile import BadZipFile, ZipFile
import zlib

from browserdesk.policy import ALLOW_ARCHIVES, PORTABLE
from enterprise import agent_math, agent_sensitivity, azure_invoice, close_math, native_cost
from enterprise import forecast_evidence, invoice_math, provider_cost, provider_json, service_statement, watch_math
from evidence.ingest import display, money
from forecast import iso_day
from operations import utc
from opportunities import intake
from pilot import finance


def _require(value, message):
    if not value:
        raise finance.Hold(message)


def _payload(item):
    extension, encoded = item["format"], item["data"]
    # Both original imports and restored sources (and invoice attachments)
    # pass through here before any workbook reader or decompressor runs.
    if not ALLOW_ARCHIVES and not PORTABLE:
        _require(extension in ("csv", "tsv", "json"),
                 "Use an original uncompressed CSV, TSV or JSON export. This edition cannot open XLSX or gzip.")
    compressed = extension in ("csv.gz", "tsv.gz", "json.gz")
    _require(compressed or extension in ("csv", "xlsx", "tsv", "json"), "Choose CSV, TSV, XLSX or JSON.")
    _require(isinstance(encoded, str) and len(encoded) <= 4 * ((finance.MAX_BYTES + 2) // 3),
             "Choose a file up to 1,000,000 bytes.")
    raw = b64decode(encoded, validate=True)
    _require(0 < len(raw) <= finance.MAX_BYTES, "Choose a nonempty file up to 1,000,000 bytes.")
    if not ALLOW_ARCHIVES and not compressed and extension != "xlsx":
        _require(not raw.startswith((b"PK\x03\x04", b"\x1f\x8b")),
                 "Choose an original uncompressed export. Renaming a file does not change its format.")
    if compressed and PORTABLE:
        from browserdesk.portable import gunzip
        return gunzip(raw), extension.removesuffix(".gz"), True
    if compressed:
        # Read a single CRC-checked gzip member in memory. Never trust the size or name
        # in a header, extract to disk, concatenate reports or ignore trailing content.
        stream = zlib.decompressobj(wbits=16 + zlib.MAX_WBITS)
        try:
            raw = stream.decompress(raw, finance.MAX_BYTES + 1)
        except zlib.error:
            raise finance.Hold("Check the gzip download. Request the complete original file.") from None
        _require(0 < len(raw) <= finance.MAX_BYTES, "Use one nonempty gzip file up to 1 MB after decompression.")
        _require(stream.eof and not stream.unused_data and not stream.unconsumed_tail,
                 "Use one complete gzip member. Multiple reports or trailing data need separate review.")
        extension = extension.removesuffix(".gz")
    return raw, extension, compressed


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


def _native_rows(rows, provider, expected):
    """Use each original line exactly once, never infer a printed control."""
    bill = _canonical(intake.FIELDS, ((day, provider, amount, "USD") for day, amount in rows))
    _require(money(bill["total"], aggregate=True) == money(expected, aggregate=True),
             "The source report differs from the daily charges. Request a complete report.")
    return bill


@dataclass(frozen=True)
class _Input:
    """Only the minimized bill crosses the worker boundary."""
    bill: dict
    scope: tuple = ()
    reference: str | None = None
    cost: dict | None = None


def _csv(raw):
    # Match only known signatures. Never retry a held native file under a
    # different layout or return invoice, account or subscription IDs to the DOM.
    head = re.split(rb"[\r\n]", raw.removeprefix(b"\xef\xbb\xbf"), maxsplit=1)[0]
    _require(len(head) <= 16_384, "Use a single line of column names with no more than 16,384 bytes.")
    fields = next(csv.reader([head.decode("utf-8")], strict=True), [])
    if head == close_math.HEADER.encode():
        bill = service_statement.read(raw)
        if "identity" in bill:
            identity = bill.pop("identity")
            bill.pop("service")
            bill.pop("statement_hash")
            bill.update(profile="Service statement", cycleEnd=bill["end"])
            return _Input(bill, (identity["account"], identity["scope"]), identity["document"])
    elif azure_invoice.REQUIRED <= {name.lower() for name in fields}:
        try:
            report = azure_invoice.read_cost(raw)
        except ValueError as error:
            raise finance.Hold(str(error)) from None
        rows = ((line["day"], line["amount"]) for line in report["lines"])
        bill = _native_rows(rows, "Microsoft Azure", report["cost"])
        bill.update(profile="Azure MCA · actual cost", cycleEnd=report["end"], invoiceEligible="Azure",
                    invoiceIssuerBound=True)
        scope = tuple(report[k] for k in ("payer", "profile", "subscription", "service"))
        return _Input(bill, scope, report["ref"], report)
    elif set(native_cost.CUR) <= set(fields) or set(native_cost.FOCUS) <= set(fields):
        try:
            report = native_cost.project(raw)
        except ValueError as error:
            raise finance.Hold(str(error)) from None
        rows = ((line["start"][:10], line["amount"]) for line in report["lines"])
        bill = _native_rows(rows, report["provider"], report["total"])
        bill.update(profile=report["profile"], cycleEnd=report["end"])
        scope = tuple(report[k] for k in ("rule", "schema", "label", "entity", "seller"))
        if (report["profile"] == native_cost.AWS and report["account"] == report["payer"]
                and report["through"] == report["end"] and report["invoice"]
                and report["invoice"].casefold() not in {"none", "unknown", "null", "n/a", "pending"}):
            bill["invoiceEligible"] = "AWS"
            # CUR can omit the issuer. A single check still works, but only a
            # named seller binds successive matched documents to one issuer.
            bill["invoiceIssuerBound"] = bool(report.get("seller"))
        return _Input(bill, scope, report["invoice"], report)
    return _Input(finance.parse(raw, "csv"))


def _api(raw):
    try:
        report = provider_cost.parse(raw).get("reading")
    except ValueError:
        raise finance.Hold("Use one ungrouped, complete OpenAI or Claude daily USD cost response. "
                           "For ordinary JSON choose a flat array of daily charges.") from None
    _require(report, "Use a complete daily cost export. An invoice alone cannot establish daily charges.")
    lines = report["lines"]
    rows = ((line["day"], line["amount"]) for line in lines)
    bill = _native_rows(rows, report["api"], report["cost"])
    # The native reader sorts by day. Restore references to the physical
    # positions in the unmodified data array, including out-of-order buckets.
    for row, line in zip(bill["rows"], lines, strict=True):
        row["number"] = line["number"] + 1
    bill["profile"] = report["api"] + " · daily costs"
    return bill


def _workbook(raw):
    # The general-purpose CLI permits much larger workbooks. Bound expanded
    # content before its XML reader runs in this memory-constrained worker.
    _require(raw.startswith(b"PK\x03\x04") and raw.count(b"PK\x01\x02") <= 256,
             "Choose one values-only XLSX sheet with up to 500 charges.")
    titles = finance.CHARGE_TABS + ("daily costs",)
    if PORTABLE:
        from browserdesk.portable import read
        return finance.parse(raw, "xlsx", workbook_reader=read, titles=titles)
    try:
        with ZipFile(BytesIO(raw)) as book:
            _require(sum(entry.file_size for entry in book.infolist()) <= 8_000_000,
                     "Workbook exceeds 8 MB expanded. Export the same daily charges as CSV.")
    except (BadZipFile, OSError, NotImplementedError):
        raise finance.Hold("Check the workbook. Choose an intact XLSX or export the daily rows as CSV.") from None
    return finance.parse(raw, "xlsx", titles=titles)


def _parse(item):
    raw, extension, compressed = _payload(item)
    if extension == "csv":
        item = _csv(raw)
    elif extension == "tsv":
        item = _Input(_tsv(raw))
    elif extension == "json":
        page = raw.removeprefix(b"\xef\xbb\xbf").lstrip().startswith(b"{")
        item = _Input(_api(raw) if page else _flat(raw))
    else:
        item = _Input(_workbook(raw))
    bill = item.bill
    bill.update(format=extension.upper(), compressed=compressed)
    bill.setdefault("profile", "Daily charges")
    bill.setdefault("cycleEnd", "")
    bill.setdefault("invoiceEligible", "")
    return item


def _invoice(source, payload):
    issuer = source.bill["invoiceEligible"]
    _require(issuer, "Choose one eligible complete AWS CUR or Azure MCA billing period first.")
    if PORTABLE or ALLOW_ARCHIVES:
        _require(payload["format"] == "json" and len(payload["data"]) <= 4 * ((200_000 + 2) // 3),
                 "Choose an original invoice JSON up to 200 KB.")
    raw, extension, _ = _payload(payload)
    _require(extension == "json" and len(raw) <= 200_000, "Choose an original invoice JSON up to 200 KB.")
    try:
        if issuer == "AWS":
            doc = invoice_math.read(raw)
            delta = invoice_math.compare(doc, source.cost)
        else:
            doc = azure_invoice.invoice(provider_json.decode(raw), raw)
            delta = azure_invoice.match(doc, source.cost)
    except ValueError as error:
        raise finance.Hold(str(error)) from None
    # A discrepancy is a result. Never spread it across dates, include tax in
    # exported usage, or turn arithmetic agreement into proof of payment.
    return dict(before=doc["before"], tax=doc["tax"], total=doc["total"],
                cost=source.bill["total"], delta=delta)


def _budget_rows(bill):
    """Use the same exact daily amounts for presentation eligibility and the actual check."""
    if bill["currency"] != "USD":
        return None
    totals = {}
    for row in bill["rows"]:
        day = row["date"]
        totals[day] = totals.get(day, 0) + money(row["amount"])
    rows = [[day, display(value)] for day, value in sorted(totals.items())]
    return rows if all(re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,2})?", row[1]) for row in rows) else None


def _budget(bill, options, today, rows):
    """Only complete UTC series in an explicitly confirmed USD cycle qualify."""
    _require(bill["currency"] == "USD", "The budget monitor requires USD. No exchange rates are applied.")
    _require(isinstance(options, dict) and options.get("matched") is True,
             "Confirm that the export covers the entire budget scope from the first day of the cycle.")
    try:
        end = iso_day(options.get("end"))
    except ValueError:
        raise finance.Hold("Choose the last UTC date of this billing cycle.") from None
    _require(str(end) >= bill["end"], "The budget ends before the last reported day.")
    _require(not bill["cycleEnd"] or str(end) == bill["cycleEnd"],
             "Use the cycle end printed in the source export.")
    policy = dict(kind="USD", scope="Selected export", start=bill["start"], end=str(end),
                  threshold=95, freshness=0, limit=options.get("limit"))
    _require(rows is not None,
             "Budget checks need daily totals up to 12 digits in exact USD cents. Do not round source amounts.")
    try:
        result = watch_math.evaluate(policy, rows, today)
    except ValueError as exc:
        raise finance.Hold(str(exc)) from None
    # The monitor emits exact money strings. Its integer risk bands can also
    # exceed JavaScript's safe range for large totals against tiny limits.
    for key in ("risk_band", "outlook_band"):
        if result[key] > 2**53 - 1:
            result[key] = str(result[key])
    return result


def _capacity(request):
    """Mirror the private form limits. Keep user-entered simulation inputs out of bills."""
    plan, growth = request["plan"], request.get("growth", 0)
    _require(isinstance(plan, dict) and plan.get("matched") is True,
             "Confirm a complete log for one dedicated workload and credit pool.")
    _require(type(growth) is int and growth in range(-100, 101, 5),
             "Choose a workload change from −100% to +100% in steps of 5%.")
    try:
        start, through, end = (iso_day(plan.get(k)) for k in ("start", "through", "end"))
    except ValueError:
        raise finance.Hold("Choose valid UTC dates for the cycle and task log.") from None
    _require(start <= through < end and (end - start).days < 366,
             "Allow a complete day and a future day in a cycle of up to 366 days.")
    for field in ("allowance", "used"):
        value = plan.get(field)
        _require(isinstance(value, str) and re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,6})?", value)
                 and value.strip("0."), "Use positive credit amounts up to 12 digits with at most six decimals.")
    price = plan.get("price", "")
    _require(price == "" or (isinstance(price, str) and re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,9})?", price)),
             "Use USD per excess credit with up to nine decimals, or leave the price blank if unknown.")
    _require(isinstance(plan.get("completed"), str) and re.fullmatch(r"[1-9][0-9]{0,11}", plan["completed"]),
             "Enter a positive whole number of completed tasks up to 12 digits.")
    inputs = dict(plan, price=price)
    result = agent_math.calculate(inputs, growth)
    agent_sensitivity.stress(inputs, {growth: result["scenario"]})
    return dict(result, start=str(start), through=str(through), end=str(end),
                basis=agent_sensitivity.basis(through, end, utc().date()))


def _offset(analysis):
    """Only describe a net offset if every provider is observed in both periods."""
    drivers = analysis["drivers"]
    if (len(drivers) < 2 or not analysis["change"] or
            any("Absent" in (d["before"], d["after"]) for d in drivers)):
        return None
    def units(value):
        return (-1 if value.startswith("-") else 1) * money(value.lstrip("+-"), aggregate=True)
    net = units(analysis["change"])
    lead = units(drivers[0]["change"])
    others = sum(units(d["change"]) for d in drivers[1:])
    _require(lead + others == net, "Check provider totals before comparing.")
    if net * others < 0 and all(units(d["change"]) != lead for d in drivers[1:]):
        return display(abs(others))
    return None


def _peak(bills, analysis):
    """One observed high charge, never an inferred matched day or missing zero."""
    drivers = analysis["drivers"]
    lead = drivers[0]
    pair = len(bills) == 2
    if pair:
        if (analysis.get("match") or not analysis["change"].startswith("+")
                or any("Absent" in (d["before"], d["after"]) for d in drivers)
                or any(d["change"] == lead["change"] for d in drivers[1:])):
            return None
    elif any(d["after"] == lead["after"] for d in drivers[1:]):
        return None
    rows = [r for r in bills[-1]["rows"] if r["provider"] == lead["provider"]]
    # A single line must represent the whole observed provider-day. Skip
    # sparse, split or tied series instead of arbitrarily choosing a date.
    if len(rows) < 2 or len({r["date"] for r in rows}) != len(rows):
        return None
    if {r["date"] for r in rows} != {r["date"] for r in bills[-1]["rows"]}:
        return None
    amounts = [money(r["amount"], aggregate=True) for r in rows]
    highest = max(amounts)
    if amounts.count(highest) != 1:
        return None
    if pair:
        # A recurring high is poor evidence for investigating an increase.
        # Compare complete observed provider-days, never a single posting
        # against an aggregate or two dates that the engine couldn't match.
        previous = {}
        for row in bills[0]["rows"]:
            if row["provider"] == lead["provider"]:
                day = row["date"]
                previous[day] = previous.get(day, 0) + money(row["amount"], aggregate=True)
        if set(previous) != {r["date"] for r in bills[0]["rows"]} or highest <= max(previous.values()):
            return None
    return rows[amounts.index(highest)]


def _review(request):
    files = request["files"]
    _require(isinstance(files, list) and 1 <= len(files) <= 2, "Choose one or two billing exports.")
    parsed = list(map(_parse, files))
    order = sorted(range(len(parsed)), key=lambda i: parsed[i].bill["start"])
    inputs = [parsed[i] for i in order]
    bills = [entry.bill for entry in inputs]
    latest = bills[-1]
    needs_scope = len(bills) == 2 and request.get("sameScope") is not True
    if len(bills) == 2:
        first = bills[0]
        _require(first["profile"] == latest["profile"] and inputs[0].scope == inputs[1].scope,
                 "The cost basis, account, issuer, service or source layout differs. Review the exports separately.")
        # Match duplicate document IDs as in close_math, without relaxing
        # case-sensitive joins on account, service or issuer.
        references = [(item.reference or "").casefold() for item in inputs]
        _require(not references[0] or references[0] != references[1],
                 "These periods repeat the same document reference. Check the original records.")
        _require(all(not b["cycleEnd"] or b["end"] == b["cycleEnd"] for b in bills),
                 "Use every day in both reported billing cycles before comparing them.")
        _require(first["currency"] == latest["currency"], "Choose two exports in the same currency.")
        _require(first["end"] < latest["start"], "Choose different periods. Dates cannot overlap.")
        _require(len({r["date"] for r in first["rows"]}) == len({r["date"] for r in latest["rows"]}),
                 "Choose two periods with the same number of calendar days.")
    analysis = finance.review(latest, bills[0] if len(bills) == 2 and not needs_scope else None, include_match=True)
    result = dict(bills=bills, analysis=analysis, needsScope=needs_scope, order=order, offset=_offset(analysis),
                  peak=None if needs_scope else _peak(bills, analysis))
    rows = _budget_rows(latest)
    result["budgetEligible"] = rows is not None
    if request.get("invoice") is not None:
        result["invoice"] = _invoice(inputs[-1], request["invoice"])
    if request.get("budget") is not None:
        try:
            today = utc().date()
            result["budget"] = _budget(latest, request["budget"], today, rows)
            result["asOf"] = today.isoformat()
            result["decision"] = forecast_evidence.decision(
                dict(kind="USD", limit=request["budget"]["limit"]), result["budget"])
        except finance.Hold as exc:
            # A withheld forecast does not invalidate an independently valid bill.
            result["budgetError"] = str(exc)
    return result


def _reopen(text):
    # Decode inside the worker. Duplicate keys must never select a different
    # source than the one the reviewer intended. Never restore a saved result.
    message = "This saved file could not be opened. Choose the original billing exports."
    _require(type(text) is str and 0 < len(text) <= 2_750_000, message)
    try:
        obj = json.loads(text, object_pairs_hook=_object,
                         parse_constant=lambda _: _require(False, message))
    except (ValueError, RecursionError):
        raise finance.Hold(message) from None
    _require(type(obj) is dict and type(obj.get("version")) is int and obj["version"] == 1, message)
    files = obj.get("files")
    _require(type(files) is list and 1 <= len(files) <= 2, message)
    _require(all(type(f) is dict and type(f.get("format")) is str and type(f.get("data")) is str
                 for f in files), message)
    files = [dict(format=f["format"], data=f["data"]) for f in files]
    return dict(_review(dict(files=files)), restored=files)


def dispatch(request):
    """Only return fixed recovery advice or results built from checked rows."""
    try:
        if request["op"] == "reopen":
            return dict(ok=True, **_reopen(request["saved"]))
        if request["op"] == "capacity":
            return dict(ok=True, capacity=_capacity(request))
        _require(request["op"] == "review", "Choose a billing review.")
        return dict(ok=True, **_review(request))
    except (finance.Hold, intake.Invalid) as error:
        return dict(ok=False, error=str(error))
    except (UnicodeError, csv.Error):
        return dict(ok=False, error="Check the UTF-8 encoding, columns and quotation marks.")
    except (ValueError, KeyError, TypeError, IndexError, OverflowError, RecursionError):
        return dict(ok=False, error="Check the source format and choose a complete, unmodified export.")
