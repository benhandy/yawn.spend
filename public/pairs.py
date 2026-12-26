"""Aster Studio’s two additional, fixed-scope comparisons. Build time only."""
from datetime import date, timedelta
from decimal import Decimal
from html import escape
from pathlib import Path
from types import SimpleNamespace

from pilot import finance
from pilot.report import render_brief

ROOT = Path(__file__).resolve().parents[1] / "examples/enterprise-v1"
BILLS = (
    ("previous.csv", date(2026, 2, 1), "248000.00"),
    ("current.xlsx", date(2026, 3, 1), "312000.00"),
    ("next.csv", date(2026, 3, 29), "291000.00"),
)


def _load(filename, start, total):
    bill = finance.parse((ROOT / filename).read_bytes(), filename.split(".")[1])
    if (bill["currency"] != "USD" or not bill["checked"] or bill["control"] != 86
            or bill["total"] != total or len(bill["rows"]) != 84):
        raise ValueError("Check Aster Studio’s 84 charges and printed control.")
    # Row-to-row links require the same provider and day offset, not just equal totals.
    for i, row in enumerate(bill["rows"]):
        day, provider = divmod(i, 3)
        if (row["number"] != i + 2 or row["provider"] != ("South", "North", "Harbor")[provider]
                or row["date"] != (start + timedelta(days=day)).isoformat()):
            raise ValueError("Aster Studio’s matched source coordinates changed.")
    return bill


def stable_key(drivers):
    # Public fictional fixtures only. Never link redacted private exports across reports.
    codes = {"South": "A01", "North": "A02", "Harbor": "A03"}
    return "Aster references · " + " · ".join(
        f"Provider {i} = {codes[d['provider']]}" for i, d in enumerate(drivers, 1))


def comparison_brief(before, after, result):
    revisions = [SimpleNamespace(data=bill, version=1) for bill in (before, after)]
    text = render_brief(revisions, result).replace(
        "Scope confirmed by the uploader.", "Same accounts and providers in both fictional exports.")
    text = text.replace("Aliases are omitted.", "Aliases are omitted.\n" + stable_key(result["drivers"]))
    match = result["match"]
    return ("Aster Studio · Fictional review\n" + text +
            f"\nProvider 1 · Row {match['rows'][0]['number']} in both exports\n"
            + result["next_step"].replace(match["provider"], "Provider 1") + "\n")


def _money(value, *, signed=False):
    return format(Decimal(value), "+,.2f" if signed else ",.2f").removesuffix(".00").replace("-", "−")


def _day(value):
    day = date.fromisoformat(value)
    return f"{day.day} {('Feb', 'Mar', 'Apr')[day.month - 2]}"


def _table(title, rows):
    return (f'<table><caption>{title}</caption><thead><tr>'
            '<th scope="col">Dates</th><th scope="col">Row</th><th scope="col">Earlier</th>'
            '<th scope="col">Later</th><th scope="col">Change</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>')


def _provider(before, after, driver, match, key):
    name = driver["provider"]
    rows = []
    spotlight = ""
    for a, b in zip(before["rows"], after["rows"], strict=True):
        if a["provider"] != name:
            continue
        difference = Decimal(b["amount"]) - Decimal(a["amount"])
        row = (f'<tr><th scope="row">{_day(a["date"])}<br>{_day(b["date"])}</th>'
               f'<td>{a["number"]}</td><td>{_money(a["amount"])}</td>'
               f'<td>{_money(b["amount"])}</td><td>{_money(difference, signed=True)}</td></tr>')
        if name == match["provider"] and a["date"] == match["earlier"]:
            spotlight = _table("Largest daily change · USD", [row])
        rows.append(row)
    charges = _table(f'{name} · USD · Same row in both exports', rows)
    if spotlight:
        charges = (f'<div id="south-{key}">{spotlight}</div>'
                   '<details class="pair-days"><summary>Compare all 28 days</summary>'
                   + charges + '</details>')

    return (f'<details><summary><span>{name}</span>'
            f'<span><span class="sr">Earlier </span>{_money(driver["before"])}</span>'
            f'<span><span class="sr">Later </span>{_money(driver["after"])}</span>'
            f'<strong><span class="sr">Change </span>{_money(driver["change"], signed=True)}</strong>'
            f'</summary>{charges}</details>')


def _section(key, before, after):
    result = finance.review(before, after, include_match=True)
    match = result["match"]
    drivers = result["drivers"]
    changes = {d["provider"]: d["change"] for d in drivers}
    if key == "23":
        expected = {"South": "-23000.00", "Harbor": "+1000.00", "North": "+1000.00"}
        first = "1–28 Mar"
        detail = "South fell $23,000. Harbor and North each rose $1,000."
    else:
        expected = {"South": "+55000.00", "Harbor": "-4000.00", "North": "-8000.00"}
        first = "1–28 Feb"
        detail = "South rose $55,000. North and Harbor offset $12,000 between them."
    if changes != expected or match["provider"] != "South" or match["rows"][0]["number"] != 50:
        raise ValueError("Recheck the Aster comparison before publishing.")
    order = " · ".join(f"{i} {d['provider']}" for i, d in enumerate(drivers, 1))
    total = _money(before["total"])
    title = _money(result["change"], signed=True)
    ledger = "".join(_provider(before, after, d, match, key) for d in drivers)
    brief = escape(comparison_brief(before, after, result))
    return f"""<section class="pair" data-position="${total} → $291,000 · {first} vs 29 Mar – 25 Apr 2026" data-pair="{key}" hidden data-brief="{brief}">
<div><h2><span class="sr">Change </span>{title[0]}${title[1:]}</h2>
<p>{detail}</p>
<p class="note">Check South’s usage and rates on {_day(match["earlier"])} and {_day(match["later"])}.
Charges alone cannot establish a cause or savings.</p>
<div class="actions"><a class="primary" href="#south-{key}">Trace row 50 <span aria-hidden="true">→</span></a>
<a href="#report">Finance brief ↓</a></div></div>
<div class="ledger">
<div class="line"><span>USD</span><span>Earlier</span><span>Later</span><span>Change</span></div>
{ledger}
<div class="line"><strong>Total</strong><strong>{_money(before["total"])}</strong>
<strong>{_money(after["total"])}</strong><strong>{_money(result["change"], signed=True)}</strong></div>
<details class="checks"><summary>Source files &amp; checks</summary>
<p class="note">{_day(before["start"])}–{_day(before["end"])} {before["format"]} →
{_day(after["start"])}–{_day(after["end"])} {after["format"]} · 2026.
Both exports have 84 charges matching the printed total on row 86.</p>
@scope
<p class="key">Brief key · {order}</p></details>
</div></section>"""


def render():
    first, second, third = (_load(*spec) for spec in BILLS)
    return _section("23", second, third) + _section("13", first, third)


def hold():
    """Advance only if the same importer holds a bad copy and accepts the original."""
    _load(*BILLS[-1])
    raw = (ROOT / BILLS[-1][0]).read_bytes()
    changed = raw.replace(b",Total,291000.00,USD", b",Total,291000.01,USD")
    try:
        finance.parse(changed, "csv")
    except finance.Hold as exc:
        if not str(exc).startswith("Total row 86 disagrees with the charges."):
            raise
    else:
        raise ValueError("The one-cent difference must block this import.")
    return """<details class="hold"><summary>What if the bill is off by one cent?</summary>
<p><strong>Import held.</strong> In a test copy of the third bill, row 86 says $291,000.01.
The 84 charges add up to $291,000.00. The importer stops here.</p>
<p>Check for missing or repeated charges and confirm the total with the provider.
The original export passes at $291,000.00. The held copy never enters the comparison.</p></details>"""
