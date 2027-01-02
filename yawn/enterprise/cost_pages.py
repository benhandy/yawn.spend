"""Read-only OpenAI organization costs. An injected local service supplies response bytes."""
from datetime import date, timedelta
from decimal import Decimal
import json
import re

DAY = 86400
BAD = "Check the costs export. Use complete ungrouped daily USD pages for this scope in order."


def require(ok):
    if not ok:
        raise ValueError(BAD)


def unique(pairs):
    require(len(dict(pairs)) == len(pairs))
    return dict(pairs)


def number(value):
    require(re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,2})?", value))
    return Decimal(value)


def decode(raw):
    require(isinstance(raw, bytes) and len(raw) <= 65536)
    try:
        return json.loads(raw.decode(), object_pairs_hook=unique,
                          parse_float=number, parse_constant=number)
    except (ValueError, RecursionError):
        raise ValueError(BAD) from None


def fields(obj, keys):
    require(type(obj) is dict and set(obj) == set(keys.split()))


def cents(row):
    require(type(row) is dict and row.get("object") == "organization.costs.result")
    dims = {"project_id", "line_item", "api_key_id", "user_id", "model", "api_source"}
    require(set(row) <= dims | {"object", "amount"} and all(row.get(k) is None for k in dims))
    amount = row.get("amount")
    fields(amount, "currency value")
    value = amount["value"]
    require(amount["currency"] == "usd" and type(value) in (int, Decimal))
    return format(number(str(value)).normalize(), "f")


def epoch(iso):
    return (date.fromisoformat(iso) - date(1970, 1, 1)).days * DAY


def collect(policy, end_time, fetch):
    """fetch(method, path, params) returns one decoded page. Fail the entire read on any gap."""
    start = epoch(policy["start"])
    require(policy["kind"] == "USD" and type(end_time) is int and end_time % DAY == 0
            and start < end_time <= min(start + 366 * DAY, epoch(policy["end"]) + DAY))
    params = dict(start_time=start, end_time=end_time, bucket_width="1d", limit=31)
    rows, seen = [], set()
    while True:
        page = fetch("GET", "/v1/organization/costs", params.copy())
        fields(page, "object has_more next_page data")
        require(page["object"] == "page" and type(page["has_more"]) is bool
                and isinstance(page["data"], list) and 1 <= len(page["data"]) <= 31)
        for item in page["data"]:
            fields(item, "object start_time end_time results")
            t = start + len(rows) * DAY
            require(item["object"] == "bucket" and type(item["start_time"]) is int
                    and type(item["end_time"]) is int and item["start_time"] == t
                    and item["end_time"] == t + DAY <= end_time
                    and type(item["results"]) is list and len(item["results"]) == 1)
            rows.append([str(date(1970, 1, 1) + timedelta(days=t // DAY)), cents(item["results"][0])])
        token = page["next_page"]
        if not page["has_more"]:
            require(token is None and t + DAY == end_time)
            return rows
        require(t + DAY < end_time and type(token) is str and 0 < len(token) <= 512
                and token.isprintable() and token not in seen)
        seen.add(token)
        params["page"] = token


def parse(raw, policy):
    bundle = decode(raw)
    fields(bundle, "scope start_time end_time pages")
    require(bundle["scope"] == policy["scope"] and type(bundle["start_time"]) is int
            and bundle["start_time"] == epoch(policy["start"]) and type(bundle["pages"]) is list)
    pages = iter(bundle["pages"])

    def replay(method, path, params):
        entry = next(pages, None)
        fields(entry, "page response")
        require(entry["page"] == params.get("page"))
        return entry["response"]

    rows = collect(policy, bundle["end_time"], replay)
    sentinel = object()
    require(next(pages, sentinel) is sentinel)
    return rows


def service_snapshot(policy, end_time, request, wait):
    """Synthetic transport boundary. Retry one cursor at a time, never commit pages.

    request(method, route, params) returns status, headers, bytes. Inject both
    operations. No worker sleeps or remote transport in the local reader.
    """
    remaining = 3
    size = 0

    def fetch(method, route, params):
        nonlocal remaining, size
        while True:
            try:
                status, headers, raw = request(method, route, params.copy())
            except (TimeoutError, ConnectionError):
                status, headers, raw = 503, {}, b""
            if status == 200:
                require(isinstance(raw, bytes))
                size += len(raw)
                require(size <= 65536)
                return decode(raw)
            if status in (401, 403):
                raise PermissionError("Check organization reporting permissions.")
            if status not in (408, 429, 500, 502, 503, 504):
                raise ValueError("The reporting service declined this request.")
            if not remaining:
                raise TimeoutError("Retry budget exhausted. Recheck the entire period later.")
            delay = 2 ** (3 - remaining)
            retry = next((value for key, value in headers.items() if key.lower() == "retry-after"), None)
            if retry is not None:
                if not isinstance(retry, str) or not re.fullmatch("[0-9]{1,2}", retry) or int(retry) > 60:
                    raise TimeoutError("Defer this export until the service permits another request.")
                delay = max(delay, int(retry))
            remaining -= 1
            wait(delay)

    return collect(policy, end_time, fetch)
