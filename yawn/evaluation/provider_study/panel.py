"""Fictional billing study. Hand-set outcomes from the published four-field contract.

No vendor compatibility is asserted. Do not adjust expectations to match a reader.
The scope flag describes information known to the simulated owner alone.
"""
import csv
from datetime import date, timedelta
from io import BytesIO, StringIO
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZipInfo


HEADER = ("date", "provider", "amount", "currency")
MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006"
MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml."


def workbook(rows, sheet="Charges", shared=False, numeric=False, extra=False, reverse=False):
    """Produce tiny OPC workbooks, omitting blank cells entirely."""
    strings = {}
    parts = {}
    overrides = []
    links = []
    sheets = []

    def add(path, kind, body):
        parts[path] = body
        overrides.append(f'<Override PartName="/{path}" ContentType="{MIME}{kind}+xml"/>')

    def link(kind, target):
        rid = f"rId{len(links) + 1}"
        links.append(f'<Relationship Id="{rid}" Type="{REL}/{kind}" Target="{target}"/>')
        return rid

    def cell(i, j, value):
        if value == "":
            return ""
        ref = f"{chr(65 + j)}{i}"
        if numeric and i > 1 and rows[0][j] == "amount":
            return f'<c r="{ref}"><v>{value}</v></c>'
        if shared:
            idx = strings.setdefault(value, len(strings))
            return f'<c r="{ref}" t="s"><v>{idx}</v></c>'
        return f'<c r="{ref}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'

    tabs = [(sheet, rows)]
    if extra:
        tabs.append(("Rebates", [("account", "credit"), ("DE-7", "12.20")]))
    for k, (name, table) in enumerate(tabs, 1):
        target = f"worksheets/sheet{k}.xml"
        rid = link("worksheet", target)
        sheets.append(f'<sheet name="{name}" sheetId="{k}" r:id="{rid}"/>')
        data = []
        for i, row in enumerate(table, 1):
            cells = "".join(cell(i, j, value) for j, value in enumerate(row))
            data.append(f'<row r="{i}">{cells}</row>')
        add("xl/" + target, "worksheet",
            f'<worksheet xmlns="{MAIN}"><sheetData>{"".join(data)}</sheetData></worksheet>')
    if shared:
        link("sharedStrings", "sharedStrings.xml")
        items = "".join(f"<si><t>{escape(value)}</t></si>" for value in strings)
        add("xl/sharedStrings.xml", "sharedStrings", f'<sst xmlns="{MAIN}">{items}</sst>')
    add("xl/workbook.xml", "sheet.main",
        f'<workbook xmlns="{MAIN}" xmlns:r="{REL}"><sheets>{"".join(sheets)}</sheets></workbook>')
    parts["_rels/.rels"] = (
        f'<Relationships xmlns="{PKG}/relationships"><Relationship Id="rId1" '
        f'Type="{REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    parts["xl/_rels/workbook.xml.rels"] = (
        f'<Relationships xmlns="{PKG}/relationships">{"".join(links)}</Relationships>')
    parts["[Content_Types].xml"] = (
        f'<Types xmlns="{PKG}/content-types"><Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        f'<Default Extension="xml" ContentType="application/xml"/>{"".join(overrides)}</Types>')
    out = BytesIO()
    with ZipFile(out, "w") as archive:
        for path in sorted(parts, reverse=reverse):
            archive.writestr(ZipInfo(path, (2020, 1, 1, 0, 0, 0)), parts[path].encode())
    return "xlsx", out.getvalue()


def table(rows, *, quoted=False, **options):
    if options:
        return workbook(rows, **options)
    out = StringIO(newline="")
    csv.writer(out, quoting=csv.QUOTE_ALL if quoted else csv.QUOTE_MINIMAL).writerows(rows)
    return "csv", out.getvalue().encode()


def daily(*items, unit="USD", control=None, order=(0, 1, 2, 3), **options):
    rows = [HEADER, *((day, name, amount, unit) for day, name, amount in items)]
    if control is not None:
        rows.append(("", "Total", control, unit))
    return table([tuple(row[j] for j in order) for row in rows], **options)


def single(day, amount="12", alias="Larch", **options):
    return daily((day, alias, amount), **options)


class Panel:
    def __init__(self, prefix):
        self.prefix = prefix
        self.rows = []

    def add(self, name, family, files, expected, reason, **fields):
        self.rows.append(dict(id=self.prefix + "-" + name, family=family, files=list(files),
                              expected=expected, reason=reason, **fields))

    def hold(self, name, family, reason, *files, compare=False):
        stage = "comparison" if compare else ("second" if len(files) == 2 else "first")
        self.add(name, family, files, "hold", reason, hold_stage=stage)

    def accept(self, name, family, reason, currency, total, checked, file, **fields):
        self.add(name, family, [file], "accept", reason, currency=currency,
                 totals=[total], checked=[checked], **fields)

    def pair(self, name, family, reason, currency, totals, checked, change, a, b, **fields):
        self.add(name, family, [a, b], "accept", reason, currency=currency,
                 totals=totals, checked=checked, change=change, **fields)


def discovery(p):
    a, b, c, d = ("2025-04-" + s for s in ("01", "02", "03", "08"))
    row = (a, "Larch", "12", "USD")
    start = single(a)
    for key, columns, values in [
        ("projects", "project_id,usage_day,service,net_cost,currency", [
            ("P20", a, "Inference", "8", "USD"), ("P21", a, "Inference", "8", "USD")]),
        ("meter", "window_start,model,input_tokens,output_tokens", [
            (a + "T00:00:00Z", "chat-r", "150000", "340")]),
        ("seats", "invoice,subscription,seat_count,unit_price,subtotal,currency", [
            ("INV-248", "Editor", "15", "12", "180", "USD")]),
        ("payout", "paid_at,invoice_id,amount,currency", [(a, "BT-72", "12", "USD")]),
        ("units", "date,provider,amount_cents,currency", [row]),
        ("vat", "date,provider,amount,currency,tax", [row + ("2.40",)]),
        ("allocation", "date,provider,amount,currency,account", [
            row + ("main",), row + ("sandbox",)]),
        ("account-summary", "payer,child_account,service,total,currency", [
            ("A", "A1", "Voice", "45", "USD"), ("A", "ALL", "Voice", "45", "USD")]),
    ]:
        p.hold(key, "portal downloads", "Raw fields do not establish four daily charge fields.",
               table([columns.split(","), *values]))
    p.hold("currency", "combined accounts", "Amounts in different units.", table([
        HEADER, row, (a, "Pine", "5", "CAD")]))
    p.hold("account-copy", "combined accounts", "Equal records need account evidence.",
           table([HEADER, row, row]))
    p.hold("dual", "spreadsheet edits", "Two candidate amounts.",
           table([HEADER + ("amount",), row + ("9",)], shared=True))
    p.hold("sparse", "spreadsheet edits", "Missing alias inside a row.",
           table([HEADER, row, (b, "", "4", "USD")], numeric=True))
    p.hold("tab", "spreadsheet edits", "Unapproved sheet name.", single(a, sheet="April"))
    p.hold("appendix", "spreadsheet edits", "Two worksheets.", single(a, extra=True))
    p.hold("gap", "continuity", "Middle day absent.", daily((a, "Elm", "1"), (c, "Elm", "2")))
    p.hold("refund", "role", "Signed adjustment.", single(a, "-9"))
    p.hold("paid", "role", "Payment cannot count as expense.", single(a, alias="Payment"))
    p.hold("subtotal", "role", "Summary among charges.",
           daily((a, "Elm", "6"), (a, "Subtotal", "6")))
    p.hold("dispute", "control", "One cent disagreement.", start, single(d, control="12.01"))
    p.hold("round", "control", "Displayed rounding conceals disagreement.",
           single(a, "0.005", control="0.01", shared=True))
    p.hold("window", "calendar", "Unequal day counts.", start,
           daily((b, "Larch", "6"), (c, "Larch", "6")), compare=True)
    p.hold("region", "calendar", "Different currencies.", start, single(b, unit="AUD"), compare=True)
    p.hold("edge", "calendar", "Shared boundary day.",
           daily((a, "Elm", "1"), (b, "Elm", "2")),
           daily((b, "Elm", "2"), (c, "Elm", "2")), compare=True)
    p.accept("quoted", "csv editor", "Quoted fields.", "USD", "12", False, single(a, quoted=True))
    p.accept("coins", "precision", "Exact decimal sum.", "USD", "0.3", True,
             daily((a, "Elm", "0.1"), (a, "Ash", "0.2"), control="0.30"))
    p.accept("numeric", "sheet export", "Numeric values and sparse total.", "GBP", "15.5", True,
             single(a, "15.50", control="15.5", unit="GBP", numeric=True))
    p.accept("shifted", "sheet export", "Date in final column.", "USD", "12", True,
             single(a, order=(2, 1, 3, 0), shared=True, control="12", sheet="Sheet1"))
    p.accept("shared", "sheet export", "Reused alias on successive days.", "USD", "13", False,
             daily((a, "Fir", "8"), (b, "Fir", "5"), shared=True, numeric=True))
    p.accept("nano", "precision", "Small positive charge.", "USD", "0.000000000001", False,
             single(a, "0.000000000001"))
    p.accept("matched", "combined accounts", "Equal amounts with distinct aliases.",
             "USD", "24", False, daily((a, "Fir", "12"), (a, "Elm", "12")))
    p.pair("scope", "combined accounts", "Owner alone knows the project filter changed.",
           "USD", ["12", "21"], [False, True], "+9", start, single(d, "21", control="21"),
           scope_unconfirmed=True)
    p.pair("offset", "movement", "One rise partially offset.", "USD", ["40", "46"],
           [True, False], "+6", daily((a, "Ash", "12"), (a, "Oak", "28"), control="40"),
           daily((d, "Oak", "26"), (d, "Ash", "20"), shared=True), leader="Ash")
    p.pair("different-weekday", "movement", "Totals comparable across weekdays.", "USD",
           ["12", "9"], [False, False], "-3", start, single(b, "9"))
    p.pair("absent", "movement", "Absent alias is not measured zero.", "USD",
           ["12", "15"], [False, False], "+3", start,
           daily((d, "Larch", "12"), (d, "Ash", "3")))


def holdout(p):
    a, b, c, d = "2024-02-28", "2024-02-29", "2024-03-01", "2024-03-02"
    first = single(a, "42.20", "Delta", unit="EUR", control="42.20", shared=True)
    for key, name, header, data in [
        ("market", "Reseller", "payer_id,line_type,sku,charge,unit", [
            ("F3", "usage", "TTS", "7", "EUR"), ("F3", "discount", "TTS", "-1", "EUR")]),
        ("wallet", "Wallet", "transaction,posted,credit,debit,balance", [
            ("funds", b, "150", "", "150"), ("draw", c, "", "11", "139")]),
        ("rollup", "Consolidated", "day,parent,account,net,unit", [
            (b, "RG", "RG01", "55", "EUR"), (b, "RG", "RG02", "15", "EUR"),
            (b, "RG", "RG", "70", "EUR")]),
        ("reservation", "Commitments", "term,capacity,fee,applied,unused", [
            ("FY24", "GPU", "1000", "780", "220")]),
        ("regional", "Usage", "deployment,region,unit,quantity,rate", [
            ("voice", "eu", "seconds", "55", "0.03")]),
        ("settlement", "Statement", "invoice,account,due,received,ccy", [
            ("I4", "XA", "9", "", "EUR"), ("I5", "XB", "", "9", "EUR")]),
    ]:
        p.hold(key, "supplier workbooks", "Not a normalized daily charges worksheet.",
               table([header.split(","), *data], sheet=name, shared=True, reverse=True))
    entry = (b, "Delta", "42.20", "EUR")
    p.hold("banner", "regional editor", "Heading displaced by title.",
           table([("Group 7 Europe",), HEADER, entry]))
    p.hold("local", "regional editor", "Semicolon file with decimal comma.",
           ("csv", b"date;provider;amount;currency\r\n2024-02-29;Delta;42,20;EUR\r\n"))
    p.hold("pivot", "regional editor", "Accounts distributed across columns.",
           table([("date", "West", "East", "currency"), (b, "5", "3", "EUR")], shared=True))
    p.hold("dual-unit", "regional editor", "Duplicate currency headings.",
           table([HEADER + ("currency",), entry + ("GBP",)]))
    p.hold("missing-unit", "regional editor", "Currency absent from second detail.",
           table([HEADER, entry, (c, "Delta", "9", "")], shared=True))
    p.hold("projection", "account merging", "Duplicate daily evidence across accounts.", first,
           table([HEADER, entry, (b, "Nova", "9", "EUR"), entry], shared=True))
    p.hold("conversion", "account merging", "Control in another currency.",
           table([HEADER, entry, ("", "Total", "42.20", "USD")], shared=True))
    p.hold("equal-payment", "account merging", "Equal payment cannot establish account.",
           table([HEADER, entry, (b, "Payment", "42.20", "EUR")], numeric=True))
    p.hold("rebate", "account merging", "Credit line is not usage.",
           table([HEADER, entry, (b, "Credit", "1", "EUR")]))
    p.hold("precision", "ledger limits", "Thirteenth decimal place.", single(c, "0.0000000000001"))
    p.hold("large", "ledger limits", "Sixteen integer digits.", single(c, "1000000000000000"))
    p.hold("leap", "month close", "Leap day missing.", daily((a, "Zen", "1"), (c, "Zen", "1")))
    p.hold("invalid", "month close", "Impossible date.", first, single("2024-02-30", unit="EUR"))
    p.hold("tiny", "month close", "One trillionth control discrepancy.", first,
           single(b, "42.200000000001", unit="EUR", control="42.20", numeric=True))
    p.hold("nested", "month close", "Nested calendar windows.", first,
           daily((a, "Delta", "10"), (b, "Delta", "9"), unit="EUR"), compare=True)

    def window(start, count):
        return daily(*[((start + timedelta(days=i)).isoformat(), "Desk", "1")
                       for i in range(count)], control=str(count), reverse=True, shared=True)

    jan = window(date(2024, 1, 1), 31)
    p.hold("months", "month close", "Full months of different lengths.", jan,
           window(date(2024, 2, 1), 29), compare=True)
    p.pair("flat", "month close", "Equal complete windows separated by a gap.",
           "USD", ["31", "31"], [True, True], "0", jan, window(date(2024, 3, 1), 31))
    p.accept("leap-covered", "month close", "Leap day supplied out of order.", "USD", "7", True,
             daily((c, "Zen", "1"), (a, "Zen", "2"), (b, "Zen", "4"), control="7",
                   shared=True, sheet="Daily charges", numeric=True, reverse=True))
    p.accept("upper", "ledger limits", "Full supported precision.", "USD",
             "999999999999999.999999999999", False, single(c, "999999999999999.999999999999"))
    p.accept("zero", "ledger limits", "Explicit zero alongside positive charges.", "USD", "1", True,
             daily((c, "Zen", "0"), (d, "Zen", "1"), control="1", reverse=True))
    p.accept("detail", "ledger limits", "Distinct same-day line amounts.", "USD", "7.25", False,
             daily((d, "Zen", "2.25"), (d, "Zen", "5"), order=(1, 0, 3, 2)))
    for n in (100, 101):
        file = daily(*[(c, f"Cloud{i}", "0.25") for i in range(n)], control=str(n / 4))
        if n == 100:
            p.accept("catalog", "marketplace scale", "One hundred aliases.", "USD", "25", True, file)
        else:
            p.hold("overflow", "marketplace scale", "Provider limit exceeded.", file)
    for n in (500, 501):
        file = daily(*[((date(2024, 1, 1) + timedelta(days=i // 20)).isoformat(),
                        f"Zone{i % 20}", "0.02") for i in range(n)], numeric=True, shared=True)
        if n == 500:
            p.accept("fleet", "marketplace scale", "Twenty providers over 25 days.",
                     "USD", "10", False, file)
        else:
            p.hold("long", "marketplace scale", "Row limit exceeded.", file)
    p.pair("changed-payer", "reseller scope", "Payer changed behind an unchanged provider alias.",
           "EUR", ["42.20", "42.20"], [True, False], "0", first, table([HEADER, entry]),
           scope_unconfirmed=True)
    p.pair("reverse", "closing order", "Later workbook entered first. Earlier control absent.",
           "EUR", ["42.20", "50"], [True, False], "-7.80", first,
           single("2024-02-21", "50", "Delta", unit="EUR"))
    p.pair("residual", "closing order", "Small exact increase after large offsets.",
           "USD", ["900000000000002", "900000000000002.000000000001"], [False, False],
           "+0.000000000001", daily((a, "Sky", "900000000000001"), (a, "Ray", "1")),
           daily((b, "Sky", "900000000000000"), (b, "Ray", "2.000000000001")), leader="Ray")


def cases(split):
    panel = Panel(split)
    {"discovery": discovery, "holdout": holdout}[split](panel)
    return panel.rows
