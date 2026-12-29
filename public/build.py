"""Run python -m public.build at the repository root. No customer inputs."""
import json
import os
import re
from decimal import Decimal
from html import escape
from pathlib import Path
from shutil import rmtree
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from public import orbit, pace, pairs, warning
from public.surface import BRIEFS, Links, checked_source, validate
from enterprise.agent_math import ASTER, aster_rows, calculate
from pilot.finance import parse, review

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WEB = ROOT / "web"
HOME = WEB / "home"
OUTPUT = ROOT / "reports" / "site"
ASSETS = ("inter.woff2", "mark.svg", "home/home.css", "home/interior.webp",
          "home/glass.webp", "home/vitrine.js", "home/trail.js", "home/geometry.js")
PAGES = {
    "404": ("Page unavailable", "Return to the fictional billing review."),
    "index": ("AI Spend Intelligence", "Compare two AI bills and trace the biggest change to the rows behind it."),
    "review": ("Sample review", "Trace a change in an AI bill to a provider and a date, then prepare a finance brief."),
    "original": ("Aster Studio · Archive", "Original five-day fictional billing example."),
    "guide": ("How it works", "Prepare daily AI charges for review and learn when to pause a comparison."),
    "trust": ("Trust and privacy", "What the local workspace stores, who can see it and how to erase billing records."),
    "pilot": ("Plan a pilot", "Outline a two-cycle review for your finance and IT teams. Practice with fictional exports."),
}
FILM = {"film.css", "film.js"} | {
    f"{size}.{ext}" for size in ("desktop", "mobile") for ext in ("webp", "webm", "mp4")
}
STYLES = ("pace.css", "explore.css", "warning.css")
SCRIPTS = ("review.js", "pace.js", "warning.js", "explore.js", "brief.js")
ALLOW = set(STYLES + SCRIPTS) | FILM | set(ASSETS) | {name + ".html" for name in PAGES} | {"site.css"} | BRIEFS


def sample():
    periods = [parse(checked_source(ROOT / f"examples/pilot/aster.{ext}").read_bytes(), ext)
               for ext in ("csv", "xlsx")]
    result = review(*periods)
    # The film shows these coordinates together. An unchanged net movement
    # alone would not catch a change to either cited charge.
    tuesdays = [(r["number"], r["provider"], r["date"], r["amount"])
                for period in periods for r in period["rows"] if r["number"] == 3]
    if tuesdays != [(3, "South", "2026-01-27", "100.00"), (3, "South", "2026-02-03", "189.75")]:
        raise ValueError("Recheck Tuesday evidence in both Aster cuts")
    if ([p["total"] for p in periods] != ["522.00", "602.00"] or
            not all(p["checked"] and p["control"] == 7 for p in periods) or
            result["change"] != "+80.00" or "+89.75" not in result["next_step"] or
            [(d["provider"], d["change"]) for d in result["drivers"]] !=
            [("South", "+100.00"), ("North", "-15.00"), ("Harbor", "-5.00")]):
        raise ValueError("Recheck the Aster narrative against the sample")
    rows = []
    for d in result["drivers"]:
        evidence = []
        for p in periods:
            for r in p["rows"]:
                if r["provider"] == d["provider"]:
                    evidence.append(f'<li>{r["date"]} · {p["format"]} row {r["number"]} <b>{r["amount"]}</b></li>')
        rows.append(f"""<details><summary><span>{d['provider']}</span><span><span class='sr'>January </span>{d['before']}</span>
            <span><span class='sr'>February </span>{d['after']}</span><strong><span class='sr'>Change </span>{d['change'].replace('-', '−')}</strong></summary>
            <ul>{''.join(evidence)}</ul></details>""")
    revisions = [SimpleNamespace(data=p, version=1) for p in periods]
    brief = "Aster Studio · Fictional illustration only\n" + pairs.fictional_brief(revisions, result)
    return "".join(rows), brief + "\nInvestigation\n" + result["next_step"].replace("South", "Provider 1") + "\n"


def enterprise_sample():
    """Verify every narrated figure against fixed, local fiction before publishing."""
    folder = ROOT / "examples/enterprise-v1"
    periods = [parse(checked_source(folder / name).read_bytes(), name.split(".")[1])
               for name in ("previous.csv", "current.xlsx")]
    result = review(*periods, include_match=True)
    if ([(p["start"], p["end"], p["total"]) for p in periods] != [
            ("2026-02-01", "2026-02-28", "248000.00"),
            ("2026-03-01", "2026-03-28", "312000.00")] or
            not all(p["checked"] and p["control"] == 86 and p["currency"] == "USD"
                    and len(p["rows"]) == 84 for p in periods) or
            result["change"] != "+64000.00" or "+18000.00" not in result["next_step"] or
            [(d["provider"], d["before"], d["after"], d["change"]) for d in result["drivers"]] != [
                ("South", "122000.00", "200000.00", "+78000.00"),
                ("North", "76000.00", "67000.00", "-9000.00"),
                ("Harbor", "50000.00", "45000.00", "-5000.00")]):
        raise ValueError("Recheck Aster's enterprise comparison")
    cap = calculate(ASTER, 50)
    if (cap["tasks_left"], cap["credits_per_task"], cap["remaining"], cap["days_left"],
            cap["baseline"]["tasks"], cap["scenario"]["tasks"], cap["scenario"]["excess"],
            cap["scenario"]["cost"], cap["scenario"]["first_over"]) != (
            "9,200", "60", "552,000", 12, "7,200", "10,800", "96,000", "2,400.00", "29 Apr 2026"):
        raise ValueError("Recheck Aster's separate capacity scenario")

    def money(value, sign=False):
        return format(Decimal(value), "+,.2f" if sign else ",.2f").removesuffix(".00").replace("-", "−")

    rows = []
    for driver in result["drivers"]:
        name = driver["provider"]
        groups = [[r for r in p["rows"] if r["provider"] == name] for p in periods]
        evidence = []
        tuesdays = {}
        for day, (before, after) in enumerate(zip(*groups, strict=True), 1):
            number = before["number"]
            if (number != after["number"] or before["date"] != f"2026-02-{day:02}"
                    or after["date"] != f"2026-03-{day:02}"):
                raise ValueError("Aster needs matching daily rows")
            peak = name == "South" and day == 17
            if peak and (number, before["amount"], after["amount"]) != (50, "5200.00", "23200.00"):
                raise ValueError("Recheck Aster row 50")
            delta = Decimal(after["amount"]) - Decimal(before["amount"])
            if name == "South" and day in (3, 10, 17, 24):
                tuesdays[number] = delta
            evidence.append(f'<tr class="{"peak" if peak else ""}"><th scope="row">{day}</th>'
                            f'<td>{number}</td><td>{money(before["amount"])}</td>'
                            f'<td>{money(after["amount"])}</td><td>{money(delta, True)}</td></tr>')
        headings = ('<thead><tr><th>Day</th><th>Row</th><th>Feb CSV</th>'
                    '<th>Mar XLSX</th><th>Change</th></tr></thead>')
        charges = (f"<table><caption>{name} · USD · Same row in both exports</caption>"
                   f"{headings}<tbody>{''.join(evidence)}</tbody></table>")
        if name == "South":
            if list(tuesdays) != [8, 29, 50, 71] or sum(tuesdays.values()) != 43000:
                raise ValueError("Recheck South’s four Tuesday changes")
            charges = (f'<table id="south-12"><caption>Largest change · Tuesday 17th</caption>{headings}'
                       f'<tbody>{evidence[16]}</tbody></table>'
                       '<p class="note">Check the usage log and unit rate for 17 March.</p>'
                       '<details class="all-days"><summary>Compare all 28 days</summary>'
                       '<p class="note">Including the 17th, South’s four Tuesdays rose $43,000 in total. '
                       'See rows 8, 29, 50 and 71 in both files.</p>'
                       + charges.replace('class="peak"', 'class="highlight"') + '</details>')

        # Some browsers cannot reveal a fragment inside closed details without JS.
        anchor = ' id="provider-12" open' if name == 'South' else ''
        rows.append(f"""<details{anchor}><summary><span>{name}</span>
            <span><span class="sr">February </span>{money(driver["before"])}</span>
            <span><span class="sr">March </span>{money(driver["after"])}</span>
            <strong><span class="sr">Change </span>{money(driver["change"], True)}</strong></summary>
            {charges}</details>""")
    log = "".join(f"<tr><th scope='row'>{date.day} Apr</th><td>{tasks:,}</td><td>{credits:,}</td></tr>"
                  for date, tasks, credits in aster_rows())
    return ("".join(rows), log, pairs.comparison_brief(*periods, result),
            pairs.narrative("12", *periods, result), pairs.checks("12", *periods, result))


def projections():
    """A public, non-persistent subset of the private planner's 5% stops."""
    values = {}
    for growth in range(0, 101, 5):
        projection = calculate(ASTER, growth)
        scenario = projection["scenario"]
        item = {k: scenario[k] for k in ("tasks_day", "tasks", "outside", "growth", "balance", "direction", "cost", "first_over")}
        demand = int(scenario["exact_total"]) - int(ASTER["used"])
        item["demand"] = f"{demand:,}"
        if item["direction"] == "left":
            reserve = int(projection["tasks_left"].replace(",", "")) - int(item["tasks"].replace(",", ""))
            item["reserve"] = f"{reserve:,}"
        values[item["tasks_day"].replace(",", "")] = item
    if [k for k, v in values.items() if v["direction"] == "left"][-1] != "750":
        raise ValueError("Recheck Aster's highest fitting workload step")
    return escape(json.dumps(values, separators=(",", ":")))


def followup():
    """Keep the narrative tied to the financial engine and the two original exports."""
    folder = ROOT / "examples/enterprise-v1"
    periods = [parse(checked_source(folder / name).read_bytes(), name.split(".")[1])
               for name in ("current.xlsx", "next.csv")]
    result = review(*periods, include_match=True)
    last = periods[-1]
    if (not last["checked"] or last["currency"] != "USD" or len(last["rows"]) != 84
            or last["control"] != 86 or last["total"] != "291000.00"
            or (last["start"], last["end"]) != ("2026-03-29", "2026-04-25")
            or result["change"] != "-21000.00"
            or [(r["provider"], r["change"]) for r in result["drivers"]] != [
                ("South", "-23000.00"), ("Harbor", "+1000.00"), ("North", "+1000.00")]):
        raise ValueError("Recheck the third Aster bill and provider key")
    rows = []
    for r in result["drivers"]:
        amounts = "".join(f"<td>{Decimal(r[key]):,.0f}</td>" for key in ("before", "after"))
        amounts += f'<td>{Decimal(r["change"]):+,.0f}</td>'.replace("-", "−")
        rows.append(f'<tr><th scope="row">{r["provider"]}</th>{amounts}</tr>')
    table = ('<table><caption>USD · Printed totals on row 86</caption><thead><tr>'
             '<th>Provider</th><th>Bill 2</th><th>Bill 3</th><th>Change</th></tr></thead>'
             '<tbody>' + "".join(rows) + '</tbody></table>')
    return table, pairs.comparison_brief(*periods, result)


def destinations():
    """The local sample stays independent. Release artifacts need both origins."""
    profile = os.environ.get("YAWN_SITE_PROFILE", "local")
    app, site = (os.environ.get(f"YAWN_{name}_ORIGIN") for name in ("APP", "SITE"))
    if profile == "local" and app is None and site is None:
        return "http://127.0.0.1:8771", ""
    demo = profile == "demo" and app is None
    if not site or (not demo and (profile != "release" or not app or app == site)):
        raise ValueError("Choose demo with only a site origin, release with both origins, or local without overrides")
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    for origin in ((site,) if demo else (site, app)):
        if (len(origin) > 261 or not re.fullmatch(rf"https://(?:{label}\.)+[a-z]{{2,63}}", origin)
                or origin.endswith((".localhost", ".local"))):
            raise ValueError("Expected a bare HTTPS DNS origin without a path")
    return app, site


def asset_paths():
    files = {a: WEB / a for a in ASSETS}
    files.update({name: HERE / name for name in FILM})
    files.update({asset: HERE / asset for asset in STYLES + SCRIPTS})
    files["site.css"] = HERE / "site.css"
    return files


def render(app, site, *, team=False):
    original, brief = sample()
    rows, log, current, story, checks = enterprise_sample()
    base = checked_source(HOME / "index.html").read_text(encoding="utf-8")
    intro = base.split("<main>")[1].split('<section id="example"')[0]
    # Preserve the offline hero, including its interaction layers and two-link header.
    # Only the authenticated destination and its supported task differ on the public site.
    header = base[base.index("<header>"):base.index("</header>") + len("</header>")]
    header = header.replace('href="/home"', 'href="/"')
    login = 'href="@app/login/"'
    intro = intro.replace("Or enter a total to check it against your budget.",
                          "Trace each change back to the original charges.")
    hero = (header + '\n  <main id="content" tabindex="-1">' + intro).replace('href="/workspace"', login)
    frame = checked_source(HERE / "frame.html").read_text(encoding="utf-8")
    files = asset_paths()
    table, later = followup()
    generated = {"aster.txt": brief, "aster-enterprise.txt": current, "aster-return.txt": later}
    pages = PAGES
    if app is None:
        from .demo import DEMO_PAGES, standalone
        pages = DEMO_PAGES
    for name, (title, description) in pages.items():
        source = "demo-trust" if app is None and name == "trust" else name
        body = checked_source(HERE / (source + ".html")).read_text(encoding="utf-8")
        html = frame.replace("@title", title).replace("@description", description)
        if name == "index":
            html = html[:html.index("<header>")] + hero + html[html.index("@content"):]
            html = html.replace('<body>', '<body class="home">')
        html = html.replace("@content", body).replace("@rows", original if name == "original" else rows)
        html = html.replace("@log", log).replace("@story", story)
        if name == "review":
            html = html.replace('id="experiment"', f'id="experiment" data-projections="{projections()}"')
            html = html.replace("@pairs", pairs.render()).replace("@hold", pairs.hold())
            html = html.replace("@checks", checks)
            html = html.replace("@warning", warning.render()).replace("@orbit", orbit.render())
            html = html.replace("@forecast", pace.render()).replace("@brief", escape(current))
            styles = "".join(f'<link rel="stylesheet" href="/{path}">' for path in STYLES)
            scripts = "".join(f'<script defer src="/{path}"></script>' for path in SCRIPTS)
            html = html.replace("@script", styles + scripts)
        html = html.replace("@script", '<script type="module" src="/home/vitrine.js"></script>'
                            '<link rel="stylesheet" href="/film.css">'
                            '<script type="module" src="/film.js"></script>'
                            if name == "index" else "")
        html = html.replace("@followup", table)
        if app is None:
            html = standalone(name, html, site)
        else:
            if name == "review":
                if team:
                    start = ('<p>Open the selected bills in the local team demo. Choose an owner or reviewer.</p>'
                             '<a id="continue-team" class="primary" href="@app/demo/?pair=12">Continue with Aster →</a>')
                else:
                    start = checked_source(HERE / "start.html").read_text(encoding="utf-8")
                html = html.replace("@start", start)
            html = html.replace("@app/", app + "/")
        if site and app:
            canonical = site + ("/" if name == "index" else f"/{name}.html")
            html = html.replace('content="/home/interior.webp"', f'content="{site}/home/interior.webp"')
            html = html.replace("</head>", f'<link rel="canonical" href="{canonical}">\n</head>')
        if name == "404" and app is not None:
            html = html.replace("</head>", '<meta name="robots" content="noindex">\n</head>')
        href = f'href="/{name}.html"'
        generated[name + ".html"] = html.replace(href, href + ' aria-current="page"')
    return files, generated


def build(*, team_port=None):
    app, site = destinations()
    if team_port is not None:
        if site or type(team_port) is not int or not 1 <= team_port <= 65535:
            raise ValueError("Choose a local team demo port in a local preview only.")
        app = f"http://127.0.0.1:{team_port}"
    if app is None:
        from .demo import package
        return package(site)
    files, generated = render(app, site, team=team_port is not None)
    if files != asset_paths() or set(generated) != ALLOW - files.keys():
        raise ValueError("Unexpected public inventory")
    pages = {}
    for name in PAGES:
        path = "/" if name == "index" else f"/{name}.html"
        pages[path] = Links()
        pages[path].feed(generated[name + ".html"])
    start = "/signup/" if team_port is None else "/demo/?pair=12"
    validate(pages, files, site, (app + "/login/", app + start))
    assets = {name: checked_source(path).read_bytes() for name, path in files.items()}
    _replace(assets | {name: text.encode() for name, text in generated.items()})
    return OUTPUT


def _replace(items):
    """Stage the entire checked tree on the same volume before moving the previous build."""
    if OUTPUT.parent.is_symlink() or OUTPUT.is_symlink() or (OUTPUT.exists() and not OUTPUT.is_dir()):
        raise ValueError("Build destination must be a real directory")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT.parent) as temp:
        stage = Path(temp) / "site"
        (stage / "home").mkdir(parents=True)
        for name, data in items.items():
            (stage / name).write_bytes(data)
        # Keep the last good tree outside automatic staging cleanup, even if
        # the filesystem fails a second time during rollback.
        previous = OUTPUT.with_name("." + OUTPUT.name + "-previous")
        if previous.exists() or previous.is_symlink():
            raise ValueError(f"Inspect the previous build at {previous} before rebuilding")
        if not OUTPUT.exists():
            stage.rename(OUTPUT)
            return
        for path in OUTPUT.rglob("*"):
            name = path.relative_to(OUTPUT).as_posix()
            allowed = path.is_dir() if name == "home" else name in ALLOW and path.is_file()
            if path.is_symlink() or not allowed:
                raise ValueError("Unexpected public file. Choose an empty reports/site directory.")
        OUTPUT.rename(previous)
        try:
            stage.rename(OUTPUT)
        except BaseException:
            previous.rename(OUTPUT)
            raise
        rmtree(previous)


if __name__ == "__main__":
    print(build())
