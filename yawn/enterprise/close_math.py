"""A narrow USD service-charge comparison. No allocation or settlement inference."""
import csv
from datetime import date
from hashlib import sha256
from io import StringIO
import re

from evidence.ingest import check, display, money

RULE = "service-usd-v1"
HEADER = "source,document,account,scope,start,end,currency,basis,date,provider,line,amount"
LIMIT = 200_000


def identifier(text):
    return (re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ./_-]{0,71}", text)
            and text == text.strip() and text.casefold() not in {"unknown", "n/a", "none", "null", "mixed"})


def day(text):
    try:
        result = date.fromisoformat(text)
        check(str(result) == text)
        return result
    except ValueError:
        raise ValueError("Use UTC dates in YYYY-MM-DD format.") from None


def parse(text, source):
    check(0 < len(text) <= LIMIT and len(text.encode()) <= LIMIT,
          f"Provide a {source} CSV up to 200,000 bytes.")
    reader = csv.reader(StringIO(text, newline=""), strict=True)
    check(next(reader, []) == HEADER.split(","), f"Use the exact {source} header shown below.")
    rows, ids, charges, dates = [], set(), set(), set()
    for n, fields in enumerate(reader, 2):
        check(n <= 501 and len(fields) == 12 and reader.line_num == n,
              f"Use at most 500 single-line {source} records with all 12 fields.")
        kind, doc, account, scope, start, end, currency, basis, when, provider, line, amount = fields
        check(kind == source and currency == "USD" and basis == "service",
              f"Check {source} row {n}. Only USD service charges qualify.")
        check(all(identifier(x) for x in (doc, account, scope, provider, line)),
              f"Check the identifiers on {source} row {n}. Use explicit source references.")
        if not rows:
            identity = fields[:8]
            days = (day(end) - day(start)).days + 1
            check(1 <= days <= 366, "Use a single period of 1–366 days.")
        check(fields[:8] == identity, f"Keep one document, account, scope and period per {source}.")
        check(start <= str(day(when)) <= end, f"Check {source} date on row {n}.")
        if source == "usage":
            check(provider == "ALL" and when not in dates and re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,2})?", amount),
                  "Use one ALL usage total per day with at most two decimals.")
        else:
            check(provider.casefold() != "all", "Use independent statement detail. ALL is reserved for usage.")
        value = money(amount)
        key = (when, provider.casefold(), value)
        check(line not in ids and key not in charges, f"Resolve the repeated {source} line at row {n}.")
        ids.add(line)
        charges.add(key)
        dates.add(when)
        rows.append(dict(date=when, provider=provider, line=line, amount=display(value), number=n))
    check(rows and len(dates) == days, f"Supply each closed UTC day in {source}. Never infer missing days.")
    return dict(document=doc, account=account, scope=scope, start=start, end=end, rows=rows,
                digest=sha256(text.encode()).hexdigest(), total=display(sum(money(r["amount"]) for r in rows)))


def compare(usage, statement):
    try:
        u, s = parse(usage, "usage"), parse(statement, "statement")
    except csv.Error:
        raise ValueError("Check the CSV quoting and field sizes.") from None
    check(u["document"].casefold() != s["document"].casefold(), "Provide two independently sourced documents.")
    for field in ("account", "scope", "start", "end"):
        check(u[field] == s[field], f"The {field} differs. Choose matching source evidence.")
    delta = money(s["total"], aggregate=True) - money(u["total"], aggregate=True)
    return dict(rule=RULE, usage=u, statement=s, difference=display(delta),
                outcome="variance" if delta else "agree")


def bind(pair, state, bill):
    """Reconcile every source line against the two accepted projections."""
    policy = state["policy"]
    u, s = pair["usage"], pair["statement"]
    check(state["result"]["status"] == "closed" and policy["kind"] == "USD"
          and not policy.get("synthetic") and not policy["paused"], "Use a closed USD cycle with actual imports.")
    check(bill["currency"] == "USD" and bill["checked"], "Save a USD statement with a matching printed Total.")
    check(f"{u['account']} / {u['scope']}" == policy["scope"]
          and " / " not in u["account"] and " / " not in u["scope"],
          "Use the monitored Account / Scope exactly. Do not infer the account from the total.")
    for key in ("start", "end"):
        check(u[key] == policy[key] == bill[key], "Select the same complete service period in both records.")
    check(sorted((r["date"], money(r["amount"])) for r in u["rows"]) ==
          [(d, money(v)) for d, v in state["rows"]], "Daily evidence differs from the accepted usage. Check corrections.")
    check([(r["date"], r["provider"], money(r["amount"])) for r in s["rows"]] ==
          [(r["date"], r["provider"], money(r["amount"])) for r in bill["rows"]]
          and money(s["total"], aggregate=True) == money(bill["total"], aggregate=True),
          "Match the saved statement’s providers, dates, amounts and original row order.")
    return pair


def differences(pair):
    """Preserve offsetting day differences, including when the cycle nets to zero."""
    charges = {}
    for row in pair["statement"]["rows"]:
        charges.setdefault(row["date"], []).append(row)
    changes = []
    for row in sorted(pair["usage"]["rows"], key=lambda r: r["date"]):
        detail = charges[row["date"]]
        total = sum(money(r["amount"]) for r in detail)
        delta = total - money(row["amount"])
        if delta:
            changes.append(dict(date=row["date"], usage=row["number"],
                                statement=", ".join(str(r["number"]) for r in detail),
                                difference=("+" if delta > 0 else "") + display(delta)))
    return changes
