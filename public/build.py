"""Run python -m public.build at the repository root. No customer inputs."""
from pathlib import Path
from shutil import copyfile
from types import SimpleNamespace

from pilot.finance import parse, review
from pilot.report import render_brief

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WEB = ROOT / "web"
HOME = WEB / "home"
OUTPUT = ROOT / "reports" / "site"
ASSETS = ("inter.woff2", "mark.svg", "home/home.css", "home/interior.webp",
          "home/glass.webp", "home/vitrine.js", "home/trail.js", "home/geometry.js")
PAGES = {
    "index": ("AI Spend Intelligence", "Compare two AI bills and trace the biggest change to the rows behind it."),
    "review": ("Aster Studio · Sample review", "Explore a fictional USD 80 increase, inspect the evidence and take away a financial brief."),
    "guide": ("How it works", "Prepare daily AI charges for review and learn when to pause a comparison."),
    "trust": ("Trust and privacy", "What the local workspace stores, who can see it and how to erase billing records."),
    "pilot": ("Plan a pilot", "Outline a two-cycle review for your finance and IT teams. Practice with fictional exports."),
}
FILM = {"film.css", "film.js"} | {
    f"{size}.{ext}" for size in ("desktop", "mobile") for ext in ("webp", "webm", "mp4")
}
ALLOW = FILM | set(ASSETS) | {name + ".html" for name in PAGES} | {"site.css", "aster.txt"}


def sample():
    periods = [parse((ROOT / f"examples/pilot/aster.{ext}").read_bytes(), ext)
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
    brief = "Aster Studio · Fictional illustration only\n" + render_brief(revisions, result)
    return "".join(rows), brief + "\nInvestigation\n" + result["next_step"].replace("South", "Provider 1") + "\n"


def build():
    rows, brief = sample()
    base = (HOME / "index.html").read_text()
    intro = base.split("<main>")[1].split('<section id="example"')[0]
    # Preserve the offline hero, including its interaction layers and two-link header.
    # Only the authenticated destination and its supported task differ on the public site.
    header = base[base.index("<header>"):base.index("</header>") + len("</header>")]
    header = header.replace('href="/home"', 'href="/"')
    login = 'href="http://127.0.0.1:8771/login/"'
    intro = intro.replace("Or enter a total to check it against your budget.",
                          "Trace each change back to the original charges.")
    hero = (header + '\n  <main id="content" tabindex="-1">' + intro).replace('href="/workspace"', login)
    frame = (HERE / "frame.html").read_text()
    files = {a: WEB / a for a in ASSETS}
    files.update({name: HERE / name for name in FILM})
    files["site.css"] = HERE / "site.css"
    generated = {"aster.txt": brief}
    for name, (title, description) in PAGES.items():
        body = (HERE / (name + ".html")).read_text()
        html = frame.replace("@title", title).replace("@description", description)
        if name == "index":
            html = html[:html.index("<header>")] + hero + html[html.index("@content"):]
            html = html.replace('<body>', '<body class="home">')
        html = html.replace("@content", body).replace("@rows", rows)
        html = html.replace("@script", '<script type="module" src="/home/vitrine.js"></script>'
                            '<link rel="stylesheet" href="/film.css">'
                            '<script type="module" src="/film.js"></script>'
                            if name == "index" else "")
        href = f'href="/{name}.html"'
        generated[name + ".html"] = html.replace(href, href + ' aria-current="page"')
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for path in OUTPUT.rglob("*"):
        if path.is_symlink() or (path.relative_to(OUTPUT).as_posix() not in ALLOW | {"home"}):
            raise ValueError("Unexpected public file. Choose an empty reports/site directory.")
    (OUTPUT / "home").mkdir(exist_ok=True)
    for name, source in files.items():
        copyfile(source, OUTPUT / name)
    for name, content in generated.items():
        (OUTPUT / name).write_text(content)
    return OUTPUT


if __name__ == "__main__":
    print(build())
