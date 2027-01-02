"""Transient daily API cost readings. No invoice, attribution or alert side effects."""
from datetime import datetime, timedelta
from hashlib import sha256
import re

from evidence.ingest import check, display, money
from . import azure_invoice, invoice_math
from .invoice_math import fields
from .provider_json import Number, decode, numeric


def unix(value):
    check(isinstance(value, Number) and re.fullmatch("[0-9]{9,10}", value.token),
          "Expected Unix seconds in the OpenAI cost report.")
    return datetime(1970, 1, 1) + timedelta(seconds=int(value.token))


def openai(row):
    fields(row, ("object", "start_time", "end_time", "results"))
    items = row["results"]
    check(row["object"] == "bucket" and isinstance(items, list) and len(items) == 1,
          "Request one ungrouped OpenAI cost result each day. Empty buckets cannot establish zero.")
    item = items[0]
    dimensions = set("line_item model token_type completion_window project_id api_key_id quantity quantity_unit "
                     "model_family api_source user_id".split())
    fields(item, dimensions | {"object", "amount", "list_amount"})
    check(item["object"] == "organization.costs.result" and all(item.get(k) is None for k in dimensions),
          "Choose ungrouped organization costs, separate from ChatGPT subscriptions.")
    for key in ("list_amount", "amount"):
        if key == "amount" or item.get(key) is not None:
            unit = fields(item[key], ("currency", "value"))
            check(unit["currency"] == "usd", "Use USD costs only.")
            numeric(unit["value"])
    return unix(row["start_time"]), unix(row["end_time"]), numeric(item["amount"]["value"])


def claude(row):
    fields(row, ("starting_at", "ending_at", "group", "cost"))
    check(isinstance(row["group"], dict) and all(v is None for v in row["group"].values()),
          "Request ungrouped Claude Analytics daily costs.")
    charge = fields(row["cost"], ("currency", "amount", "list_amount", "requests"))
    check(charge["currency"] == "USD", "Use USD costs only.")
    if "list_amount" in charge:
        money(charge["list_amount"])
    cents = money(charge["amount"])
    check(cents % 100 == 0, "This cent amount cannot be converted to USD exactly at the supported precision.")
    def timestamp(value):
        return datetime.combine(azure_invoice.boundary(value), datetime.min.time())
    return timestamp(row["starting_at"]), timestamp(row["ending_at"]), cents // 100


def daily(data, raw):
    fields(data, ("object", "data", "has_more", "next_page"))
    rows = data["data"]
    check(data["has_more"] is False and data.get("next_page") is None and
          isinstance(rows, list) and 1 <= len(rows) <= 31, "Use one complete response with 1–31 daily buckets.")
    is_openai = "object" in data
    check(not is_openai or data["object"] == "page", "Expected an OpenAI costs page.")
    lines, total = [], 0
    for i, row in enumerate(rows):
        a, b, amount = (openai if is_openai else claude)(row)
        check(a.time() == datetime.min.time() and b - a == timedelta(days=1),
              "Choose full UTC days in the cost report.")
        total += amount
        lines.append(dict(number=i, day=str(a.date()), amount=display(amount)))
    lines.sort(key=lambda line: line["day"])
    start = datetime.fromisoformat(lines[0]["day"])
    check(all(str(start.date()+timedelta(days=i)) == line["day"] for i, line in enumerate(lines)),
          "Days overlap or are missing. Check for empty or repeated buckets.")
    return dict(api="OpenAI API" if is_openai else "Claude API", lines=lines, cost=display(total),
                digest=sha256(raw).hexdigest(), start=lines[0]["day"], end=lines[-1]["day"])


def parse(raw):
    if raw.startswith((b"%PDF-", b"PK\x03\x04")):
        raise ValueError("For PDF text hints choose AWS invoices & PDF hints. For XLSX statements choose Spending.")
    if not raw.removeprefix(b"\xef\xbb\xbf").lstrip().startswith(b"{"):
        return {"report": azure_invoice.read_cost(raw)}
    data = decode(raw)
    if "InvoiceSummaries" in data:
        invoice_math.read(raw)
        raise ValueError("AWS invoice recognized. Use the AWS monthly review with a finalized CUR.")
    if "properties" in data:
        return {"doc": azure_invoice.invoice(data, raw)}
    try:
        return {"reading": daily(data, raw)}
    except KeyError:
        raise ValueError("Use Microsoft Invoices Get, OpenAI organization costs or Claude Analytics cost JSON.") from None
