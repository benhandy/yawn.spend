"""Independent daily-export panel. Expected amounts transcribed by hand.

Sources: docs/pilot.md (Input contract), docs/recurring.md (comparison).
Assume attested scope on supported pairs. A hold means no automatic acceptance
as daily expenditure or as a comparable pair. No owner corrections attempted.
"""
import csv
import hashlib
import io
import json
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZipInfo

HEADER = "date provider amount currency"
A, B, C, D = ("2024-02-28", "2024-02-29", "2024-03-01", "2024-03-02")
E, F, G = ("2024-03-06", "2024-03-07", "2024-03-08")
X = (A, "Reed", "8", "USD")
Y = (B, "Reed", "3", "USD")
Z = (C, "Reed", "2", "USD")
MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006"
MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml"


def total(value, unit="USD"):
    return "", "Total", value, unit


def sheet(*rows, header=HEADER, delimiter=",", quoted=False, eol="\r\n"):
    out = io.StringIO(newline="")
    writer = csv.writer(out, delimiter=delimiter, lineterminator=eol,
                        quoting=csv.QUOTE_ALL if quoted else csv.QUOTE_MINIMAL)
    writer.writerow(header.split())
    writer.writerows(rows)
    return "csv", out.getvalue().encode()


def _row(number, values):
    cells = []
    for index, value in enumerate(values):
        if value == "":
            continue
        ref = f'{chr(65 + index)}{number}'
        if isinstance(value, int):
            cell = f'<c r="{ref}"><v>{value}</v></c>'
        elif value.startswith("="):
            cell = f'<c r="{ref}"><f>{escape(value[1:])}</f><v>8</v></c>'
        else:
            cell = f'<c r="{ref}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
        cells.append(cell)
    return f'<row r="{number}">' + "".join(cells) + '</row>'


def book(*rows, title="Charges", extra=False, header=HEADER):
    """Minimal Office Open XML package, fixed timestamps and uncompressed parts."""
    parts = {
        "_rels/.rels": f'<Relationships xmlns="{PKG}/relationships">'
        f'<Relationship Id="rId1" Type="{REL}/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    }
    types = (f'<Types xmlns="{PKG}/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="xml" ContentType="application/xml"/>'
             f'<Override PartName="/xl/workbook.xml" ContentType="{MIME}.sheet.main+xml"/>')
    workbook = f'<workbook xmlns="{MAIN}" xmlns:r="{REL}"><sheets>'
    links = f'<Relationships xmlns="{PKG}/relationships">'
    data = "".join(_row(i, row) for i, row in enumerate([header.split(), *rows], 1))
    for i, name in enumerate([title, "Allocations"] if extra else [title], 1):
        path = f"worksheets/sheet{i}.xml"
        workbook += f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>'
        links += f'<Relationship Id="rId{i}" Type="{REL}/worksheet" Target="{path}"/>'
        types += f'<Override PartName="/xl/{path}" ContentType="{MIME}.worksheet+xml"/>'
        parts["xl/" + path] = f'<worksheet xmlns="{MAIN}"><sheetData>{data}</sheetData></worksheet>'
    parts["[Content_Types].xml"] = types + "</Types>"
    parts["xl/workbook.xml"] = workbook + "</sheets></workbook>"
    parts["xl/_rels/workbook.xml.rels"] = links + "</Relationships>"
    out = io.BytesIO()
    with ZipFile(out, "w") as archive:
        for name, content in parts.items():
            info = ZipInfo(name)
            info.create_system = 3
            archive.writestr(info, content)
    return "xlsx", out.getvalue()


def ok(key, family, reason, file, amount, unit="USD", *, later=None, leader=None):
    item = dict(id=key, family=family, reason=reason, expected="accept",
                files=[file], totals=[amount], currency=unit)
    if later:
        second, result, delta = later
        item["files"].append(second)
        item["totals"].append(result)
        item["change"] = delta
    if leader:
        item["leader"] = leader
    return item


def stop(key, family, reason, *files):
    return dict(id=key, family=family, reason=reason, expected="hold", files=list(files))


def discovery():
    return [
        ok("fern", "layout", "Fully quoted fields with LF", sheet(X, quoted=True, eol="\n"), "8"),
        ok("gale", "layout", "Control amount in column one",
           sheet(("3", "USD", B, "Reed"), ("3", "USD", "", "Total"),
                 header="amount currency date provider"), "3"),
        ok("oak", "calendar", "Unsorted leap day still present", sheet(Z, X, Y), "13"),
        ok("mist", "precision", "Carry at the trillionth",
           sheet((A, "Reed", "0.999999999999", "EUR"), (B, "Reed", "0.000000000001", "EUR"),
                 total("1", "EUR")), "1", "EUR"),
        ok("wind", "precision", "Large exact input",
           sheet((A, "Elm", "999999999999999.01", "USD")), "999999999999999.01"),
        ok("cliff", "workbook", "Integer amounts and sparse control",
           book((A, "Wave", 21, "USD"), total(21)), "21"),
        ok("rose", "workbook", "Distinct charges on same provider day",
           book(X, (A, "Reed", "0.25", "USD"), title="Daily charges"), "8.25"),
        ok("cloud", "movement", "Offset against larger increase",
           sheet(X, (A, "Flax", 10, "USD")), "18",
           later=(book((E, "Flax", 7, "USD"), (E, "Reed", 17, "USD")), "24", "+6"), leader="Reed"),
        ok("sand", "movement", "Measured zero after spend", sheet(X), "8",
           later=(sheet((B, "Reed", "0", "USD")), "0", "-8"), leader="Reed"),
        ok("rift", "movement", "Two boundaries touch without overlap",
           book(X, Y), "11", later=(sheet(Z, (D, "Reed", 10, "USD")), "12", "+1"), leader="Reed"),
        ok("bay", "coverage", "Absent alias is unknown, full reported totals remain available",
           sheet(X, Y), "11", later=(sheet((E, "Elm", 10, "USD"), (F, "Elm", 1, "USD")), "11", "+0")),
        stop("ivy", "control", "Printed value includes an extra cent", sheet(X, Y, total("11.01"))),
        stop("dusk", "control", "Only control, no evidence", book(total(8))),
        stop("snow", "calendar", "Leap day omitted", sheet(X, Z)),
        stop("hail", "calendar", "Invalid month end", sheet(("2024-04-31", *X[1:]))),
        stop("stone", "layout", "Two candidate amount positions", sheet((*X, 12), header=HEADER+" amount")),
        stop("brine", "layout", "Unstated currency", sheet(X[:3], header="date provider amount")),
        stop("foam", "layout", "Semicolon region", sheet(X, delimiter=";")),
        stop("beech", "currency", "Combined dollar denominations", sheet(X, (*Y[:3], "CAD"))),
        stop("ice", "currency", "Control in another unit", book(X, total(8, "EUR"))),
        stop("light", "precision", "Thirteenth fractional digit", sheet((A, "Reed", "1.0000000000001", "USD"))),
        stop("echo", "duplicate", "Same detail repeated despite matching total", sheet(X, X, total(16))),
        stop("bloom", "accounting", "Receipt matching a charge by amount",
             sheet(X, (A, "Payment", 8, "USD"), total(16))),
        stop("fir", "accounting", "Credit cannot be silently netted",
             sheet(X, (B, "Credit", "-1", "USD"), total(7))),
        stop("brook", "accounting", "Account column prevents scope inference",
             sheet((*X, "east"), (*Y, "west"), header=HEADER+" account")),
        stop("nest", "workbook", "Multiple active sheets", book(X, extra=True)),
        stop("wave", "workbook", "Cached formula result", book((A, "Reed", "=2*4", "USD"))),
        stop("pool", "comparison", "One overlapping day", sheet(X, Y), book(Y, Z)),
        stop("moon", "comparison", "Different currency on return",
             sheet(X), sheet((E, "Reed", 8, "GBP"))),
        stop("flint", "comparison", "Return is one day longer", book(X), sheet(Y, Z)),
    ]


def holdout():
    return [
        ok("glow", "layout", "No trailing newline", ("csv", sheet(Y, total("3.0"))[1].rstrip()), "3"),
        ok("seed", "layout", "Currency first and dates last",
           sheet(("CAD", "Ash", "5.05", C), ("CAD", "Birch", "0.15", C),
                 header="currency provider amount date"), "5.20", "CAD"),
        ok("glen", "calendar", "Cross-year daily series",
           sheet(("2023-12-31", *X[1:]), ("2024-01-01", *Y[1:])), "11"),
        ok("forest", "limits", "Exactly 100 providers",
           sheet(*[(B, f"Fir{i}", "0.01", "EUR") for i in range(100)]), "1", "EUR"),
        ok("peak", "workbook", "Sheet1 and reordered numeric column",
           book((5, C, "Elm", "GBP"), ("5.25", D, "Elm", "GBP"),
                title="Sheet1", header="amount date provider currency"), "10.25", "GBP"),
        ok("tide", "workbook", "Zero-valued charge with zero control", book((A, "Reed", 0, "USD"), total(0)), "0"),
        ok("cove", "movement", "Sub-cent change after long gap",
           sheet((C, "Lime", "0.04", "EUR")), "0.04", "EUR",
           later=(sheet(("2025-08-11", "Lime", "0.039999999999", "EUR")), "0.039999999999", "-0.000000000001"),
           leader="Lime"),
        ok("sun", "movement", "Zero baseline permits absolute change",
           book((A, "Elm", 0, "USD")), "0", later=(book((G, "Elm", 4, "USD")), "4", "+4"), leader="Elm"),
        ok("reed", "movement", "Equal opposing contributions",
           sheet(X, (A, "Elm", 6, "USD")), "14",
           later=(sheet((E, "Reed", 5, "USD"), (E, "Elm", 9, "USD")), "14", "+0")),
        ok("falls", "movement", "Lower reported total despite one rising provider",
           book(X, Y, Z, (B, "Palm", 2, "USD"), total(15)), "15",
           later=(sheet((E, "Reed", 1, "USD"), (F, "Palm", 4, "USD"), (G, "Reed", 3, "USD")), "8", "-7"),
           leader="Reed"),
        stop("brick", "control", "Two controls cannot be additive", sheet(X, total(8), total(8))),
        stop("mesa", "control", "Printed value lower by one trillionth", book(Y, total("2.999999999999"))),
        stop("field", "calendar", "Charge without date", sheet(X, ("", "Aspen", 2, "USD"))),
        stop("moss", "calendar", "Impossible leap date", book(("2023-02-29", *Y[1:]))),
        stop("ash", "layout", "Currency missing on second charge", sheet(X, (*Y[:3], ""))),
        stop("ridge", "layout", "Missing provider", book((A, "", 8, "USD"))),
        stop("path", "layout", "Quantity and price require conversion",
             sheet((A, "Dell", 2, 5, "USD"), header="date provider quantity unit_price currency")),
        stop("lake", "layout", "Regional decimal comma", sheet((A, "Bay", "12,75", "EUR"))),
        stop("vine", "layout", "Preamble before header", ("csv", b"Billing report\r\n"+sheet(X)[1])),
        stop("river", "precision", "Sixteen whole digits", book((A, "Vale", "1000000000000000", "USD"))),
        stop("rain", "precision", "Exponent notation", sheet((A, "Elm", "1e2", "USD"))),
        stop("snowcap", "duplicate", "Nonadjacent duplicated workbook record", book(X, Y, X)),
        stop("maple", "accounting", "Positive subtotal mixed with charges",
             book(X, Y, (B, "Subtotal", 11, "USD"))),
        stop("branch", "accounting", "Payment on a separate invoice",
             sheet((*X, "inv1"), (B, "Payment", 8, "USD", "inv2"), header=HEADER+" invoice_id")),
        stop("rainbow", "accounting", "Minor units unspecified conversion",
             sheet(X, header="date provider amount_cents currency")),
        stop("quartz", "accounting", "Negative charge offset concealed by positive total",
             sheet(X, (B, "Reed", "-3", "USD"), total(5))),
        stop("sunrise", "workbook", "Unrecognized tab", book(X, title="Balance")),
        stop("palm", "limits", "Provider count exceeds ceiling",
             sheet(*[(C, f"Oak{i}", 2, "USD") for i in range(101)])),
        stop("gust", "limits", "Excess distinct charge lines",
             sheet(*[(D, "Beech", i, "USD") for i in range(501)])),
        stop("crest", "comparison", "Later period missing interior day",
             book(X, Y, Z), sheet((E, *X[1:]), (G, *Z[1:]))),
        stop("petal", "comparison", "Return with broken control",
             sheet(X, total(8)), book(Y, total(4))),
        stop("slope", "comparison", "Shorter return despite equal totals",
             sheet(X, Y, Z), book((E, "Reed", 13, "USD"))),
    ]


def cases(split):
    return {"discovery": discovery, "holdout": holdout}[split]()


def seal(split):
    values = cases(split)
    for item in values:
        item["files"] = [(ext, content.hex()) for ext, content in item["files"]]
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def annotations(split):
    """Separate, independently sealed expectations added after the initial seal."""
    printed = {
        "gale": [True], "mist": [True], "cliff": [True], "glow": [True],
        "tide": [True], "falls": [True, False],
    }
    result = {}
    for item in cases(split):
        key = item["id"]
        if item["expected"] == "accept":
            result[key] = {"checked": printed.get(key, [False] * len(item["files"]))}
        elif len(item["files"]) == 2:
            result[key] = {"hold_stage": "second" if key in {"crest", "petal"} else "comparison"}
        else:
            result[key] = {"hold_stage": "first"}
    return result
