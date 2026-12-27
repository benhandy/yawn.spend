"""Aster Studio’s two additional, fixed-scope comparisons. Build time only."""
from datetime import date, timedelta
from decimal import Decimal
from html import escape
from pathlib import Path
from types import SimpleNamespace

from pilot import finance
from pilot.report import render_brief

from .surface import checked_source

ROOT = Path(__file__).resolve().parents[1] / "examples/enterprise-v1"
BILLS = (
    ("previous.csv", date(2026, 2, 1), "248000.00"),
    ("current.xlsx", date(2026, 3, 1), "312000.00"),
    ("next.csv", date(2026, 3, 29), "291000.00"),
)


def _load(filename, start, total):
    bill = finance.parse(checked_source(ROOT / filename).read_bytes(), filename.split(".")[1])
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


CODES = {"South": "A01", "North": "A02", "Harbor": "A03"}


def stable_key(drivers):
    # Public fictional fixtures only. Never link redacted private exports across reports.
    return "Aster references · " + " · ".join(
        f"Provider {i} = {CODES[d['provider']]}" for i, d in enumerate(drivers, 1))


def fictional_brief(revisions, result):
    """Public fixtures have known scope. No customer confirmed it."""
    return render_brief(revisions, result).replace(
        "Scope confirmed by the uploader.", "Same accounts and providers in both fictional exports.")


def comparison_brief(before, after, result):
    revisions = [SimpleNamespace(data=bill, version=1) for bill in (before, after)]
    text = fictional_brief(revisions, result)
    text = text.replace("Aliases are omitted.", "Aliases are omitted.\n" + stable_key(result["drivers"]))
    for i, driver in enumerate(result["drivers"], 1):
        prefix = f"Provider {i}   "
        text = text.replace("\n" + prefix, f"\n{CODES[driver['provider']]} · {prefix}")
    match = result["match"]
    dates = [_day(row["date"]) for row in match["rows"]]
    driver = result["drivers"][0]
    code = CODES[driver["provider"]]
    verb = "fell" if driver["change"].startswith("-") else "rose"
    amount = _money(abs(Decimal(driver["change"])))
    change = _money(result["change"], signed=True)
    summary = (f"Aster Studio · Fictional review · USD {change}\n"
               f"{_day(before['start'])} – {_day(before['end'])} vs "
               f"{_day(after['start'])} – {_day(after['end'])} 2026\n\n"
               f"{code} {verb} ${amount}. The other providers partly offset the change.\n"
               f"Request {code}’s usage and unit rates for {dates[0]} and {dates[1]}. "
               "The cause remains unconfirmed.")
    return (summary + "\n\nSource records\n" + text +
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


def checks(key, before, after, result):
    """Print the control and an independent tally beside one another."""
    rows = []
    for bill in (before, after):
        total = sum(Decimal(r["amount"]) for r in bill["rows"])
        if len(bill["rows"]) != 84 or bill["control"] != 86 or total != Decimal(bill["total"]):
            raise ValueError("Recheck Aster’s printed total and charge count.")
        rows.append(f'<tr><th scope="row">{_day(bill["start"])} – {_day(bill["end"])} · {bill["format"]}</th>'
                    f'<td>{_money(total)}</td><td>{_money(bill["total"])}</td></tr>')
    order = " · ".join(f"{i} {d['provider']}" for i, d in enumerate(result["drivers"], 1))
    return f"""<details class="checks" id="checks-{key}"><summary>Source files &amp; checks</summary>
<table><caption>Each file has 84 charges matching its printed total on row 86.</caption>
<thead><tr><th scope="col">2026 · USD</th><th scope="col">Rows 2–85</th><th scope="col">Row 86</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table>
<p class="note">Both exports cover the same accounts for 28 days. Matching totals don’t authenticate a bill.
The exports contain no budget.</p>
<p class="key">Brief key · {order}</p></details>"""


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

    anchor = f' id="provider-{key}"' if spotlight else ""
    return (f'<details{anchor}><summary><span>{name}</span>'
            f'<span><span class="sr">Earlier </span>{_money(driver["before"])}</span>'
            f'<span><span class="sr">Later </span>{_money(driver["after"])}</span>'
            f'<strong><span class="sr">Change </span>{_money(driver["change"], signed=True)}</strong>'
            f'</summary>{charges}</details>')


def narrative(key, before, after, result):
    """All three views use the same checked pair as its evidence and download."""
    lead = result["drivers"][0]
    match = result["match"]
    if lead["provider"] != "South" or match["provider"] != "South" or any(
            r["number"] != 50 for r in match["rows"]):
        raise ValueError("Check the leading provider and dated source rows")
    dates = [_day(r["date"]) for r in match["rows"]]
    periods = [f'{_day(b["start"])} – {_day(b["end"])}' for b in (before, after)]
    offset = sum(Decimal(d["change"]) for d in result["drivers"][1:])
    movement = "fell" if lead["change"].startswith("-") else "rose"
    other_days = Decimal(lead["change"]) - Decimal(match["change"])
    other_movement = "less" if other_days < 0 else "more"
    direction = "fell" if result["change"].startswith("-") else "rose"
    lower = direction == "fell"
    if offset == 0 or (offset < 0) == lower:
        raise ValueError("The other providers must offset South in this review.")
    chapters = [
        (f"Spending {direction}", result["change"], periods, [before["total"], after["total"]],
         "Only South billed less." if lower else "Only South billed more.",
         "A lower bill alone can’t prove savings." if lower else "Check usage and rates before approval."),
        (f"South {movement}", lead["change"],
         [d["provider"] for d in result["drivers"]], [d["change"] for d in result["drivers"]],
         "North and Harbor partly offset it.", f"South’s largest change was on {dates[1]}."),
        (f"South on {dates[1]}", match["change"], dates, [r["amount"] for r in match["rows"]],
         f"Ask South for usage and unit rates on {dates[0]} and {dates[1]}.",
         f"Other days · ${_money(abs(other_days))} {other_movement} across the period."),
    ]
    scenes = []
    for index, (label, change, labels, values, fact, caveat) in enumerate(chapters):
        figure = _money(change, signed=True)
        # Signed movements use one zero line. Bill totals start at zero.
        floor = min(Decimal(0), *map(Decimal, values))
        span = max(Decimal(0), *map(Decimal, values)) - floor
        origin = -floor * 100 / span if span else Decimal(0)
        bars = []
        for i, (name, value) in enumerate(zip(labels, values, strict=True)):
            amount = Decimal(value)
            width = abs(amount) * 100 / span if span else 0
            left = origin - width if amount < 0 else origin
            sign = ("−" if amount < 0 else "+") if index == 1 else ""
            marker = f'<rect x="{origin:.4f}%" width="1" height="8" fill="currentColor"/>' if floor else ""
            bars.append(f'<div class="bar"><span>{name}</span><strong>{sign}${_money(abs(amount))}</strong>'
                        f'<svg aria-hidden="true" width="100%" height="8">'
                        f'<rect x="{left:.4f}%" width="{width:.4f}%" height="8"/>{marker}</svg></div>')
        hidden = " hidden" if index else ""
        tag = "p" if index else "h2"
        citation = ""
        if index < 2:
            target, description = [("checks", "Check both file totals"), ("provider", "Inspect South’s charges")][index]
            citation = f' <a class="cite" href="#{target}-{key}" aria-label="{description} [{index+1}]">[{index+1}]</a>'
        scenes.append(f"""<div class="scene"{hidden}>
<div><p class="subject">{label}{citation}</p>
<{tag} class="amount"><span class="sr">Change </span>{figure[0]}${figure[1:]}</{tag}>
<p>{fact}</p><p class="note">{caveat}</p></div>
<div class="bars">{"".join(bars)}</div></div>""")
    mapping = " · ".join(f"{i} {d['provider']} ({CODES[d['provider']]})"
                         for i, d in enumerate(result["drivers"], 1))
    return f"""<div class="story" id="story-{key}" data-day="{dates[1]}" data-key="{escape(mapping)}">
<div class="stops" role="group" aria-label="Review steps" hidden>
<button type="button" aria-pressed="true">1 · Bill</button>
<button type="button" aria-pressed="false">2 · Providers</button>
<button type="button" aria-pressed="false">3 · Dates</button></div>
<div aria-live="polite" aria-atomic="true">{"".join(scenes)}</div>
<div class="turn">
<button class="back" aria-label="Previous finding" hidden>←</button>
<button class="forward primary" hidden>See provider →</button>
<a class="source-link" href="#south-{key}" aria-label="Source [3] · Row 50 · South on {dates[0]} and {dates[1]}">Source [3]</a>
<a class="report-link" href="#report" aria-label="Finance brief">Brief ↓</a>
</div></div>
<div class="ledger" id="ledger-{key}">
<div class="proof-links"><h3>By provider</h3>

<a class="return" hidden href="#story-{key}">Back to review ↑</a></div>"""


def _section(key, before, after):
    result = finance.review(before, after, include_match=True)
    match = result["match"]
    drivers = result["drivers"]
    changes = {d["provider"]: d["change"] for d in drivers}
    if key == "23":
        expected = {"South": "-23000.00", "Harbor": "+1000.00", "North": "+1000.00"}
        first = "1–28 Mar"
    else:
        expected = {"South": "+55000.00", "Harbor": "-4000.00", "North": "-8000.00"}
        first = "1–28 Feb"
    if changes != expected or match["provider"] != "South" or match["rows"][0]["number"] != 50:
        raise ValueError("Recheck the Aster comparison before publishing.")
    total = _money(before["total"])
    ledger = "".join(_provider(before, after, d, match, key) for d in drivers)
    brief = escape(comparison_brief(before, after, result))
    return f"""<section class="pair" data-position="${total} → $291,000 · {first} vs 29 Mar – 25 Apr 2026" data-pair="{key}" hidden data-brief="{brief}">
{narrative(key, before, after, result)}
<div class="line"><span>USD</span><span>Earlier</span><span>Later</span><span>Change</span></div>
{ledger}
<div class="line"><strong>Total</strong><strong>{_money(before["total"])}</strong>
<strong>{_money(after["total"])}</strong><strong>{_money(result["change"], signed=True)}</strong></div>
{checks(key, before, after, result)}
</div></section>"""


def render():
    first, second, third = (_load(*spec) for spec in BILLS)
    return _section("23", second, third) + _section("13", first, third)


def hold():
    """Advance only if the same importer holds a bad copy and accepts the original."""
    _load(*BILLS[-1])
    raw = checked_source(ROOT / BILLS[-1][0]).read_bytes()
    changed = raw.replace(b",Total,291000.00,USD", b",Total,291000.01,USD")
    try:
        finance.parse(changed, "csv")
    except finance.Hold as exc:
        if not str(exc).startswith("Total row 86 disagrees with the charges."):
            raise
    else:
        raise ValueError("The one-cent difference must block this import.")
    return """<details class="hold"><summary>When an import is held</summary>
<p><strong>Import held.</strong> A test export lists $291,000.01 on row 86. Its charges total $291,000.00.</p>
<p>Check for missing or repeated charges. The last accepted bill stays in place.</p></details>"""
