"""A closed, static Cloudflare Pages candidate. No account origin or API."""
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
import re

from .build import ALLOW, PAGES, ROOT, render

OUTPUT = ROOT / "reports/demo"
DEMO_PAGES = PAGES | {
    "trust": ("Trust and privacy", "How the fictional example works and what its figures can establish."),
    "access": ("Workspace access", "Explore the three-bill review without signing in."),
    "404": ("Page unavailable", "Return to the fictional billing review."),
}
FILES = ALLOW | {"access.html", "404.html", "robots.txt", "sitemap.xml", "_headers"}
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; form-action 'none'; "
                               "object-src 'none'; base-uri 'none'; connect-src 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cache-Control": "public, max-age=0, must-revalidate",
}


def route(name):
    return "/" if name == "index" else "/" + name


def standalone(name, html, site):
    # Preserve the complete hero. Only destinations change.
    html = html.replace('class="primary" href="@app/login/"', 'class="primary" href="/review"')
    html = html.replace('href="@app/login/"', 'href="/access"')
    if name == "review":
        html = html.replace("@start", '<p>Check two redacted exports against the file guide with Finance and IT. Keep them offline. Private intake is closed.</p>'
                            '<div class="actions"><a class="primary" href="/guide#formats">File guide →</a>'
                            '<a href="/trust">Data handling</a></div>')
    if name == "pilot":
        html = html.replace("Local rehearsal", "Fictional exercise").replace(
            "this local preview", "this demonstration").replace(
            "To rehearse a return visit, sign in locally as an owner, open Pilot and choose the fictional feed "
            "in an empty workspace.", "Open the third bill to rehearse the return visit.")
    # This target serves HTML on extensionless paths.
    html = re.sub(r'href="/([a-z]+)\.html', r'href="/\1', html)
    html = html.replace('content="/home/interior.webp"', f'content="{site}/home/interior.webp"')
    canonical = site + route(name)
    meta = ('<meta name="robots" content="noindex">' if name in {"access", "404"} else
            f'<link rel="canonical" href="{canonical}">\n<meta property="og:url" content="{canonical}">')
    if name != "index":
        href = f'href="{route(name)}"'
        html = html.replace(href, href + ' aria-current="page"')
    return html.replace("</head>", meta + "\n</head>")


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag in ("form", "iframe", "object", "embed") or (tag == "input" and values.get("type") != "range"):
            raise ValueError("Demo must not collect information")
        if "id" in values:
            self.ids.add(values["id"])
        for key in ("src", "href", "action", "poster"):
            if key in values and values.get("rel") != "canonical":
                self.links.append((tag, values[key]))


def contents(site):
    files, generated = render(None, site)
    pages = {}
    for name in DEMO_PAGES:
        html = generated[name + ".html"]
        if re.search(r"localhost|127\.0\.0\.1|@app|@start|/login/|/signup/|/verify/|/preview/", html):
            raise ValueError("Private destination in demo")
        page = pages[route(name)] = Links()
        page.feed(html)
    for path, page in pages.items():
        for tag, url in page.links:
            if tag == "a" and url == "https://github.com/benhandy/yawn.spend":
                continue
            target, _, anchor = url.partition("#")
            target = target or path
            if target in pages and (not anchor or anchor in pages[target].ids):
                continue
            if target.startswith("/") and not anchor and target[1:] in set(files) | {"aster.txt", "aster-enterprise.txt", "aster-return.txt"}:
                continue
            raise ValueError(f"Unexpected link on {path}: {url}")
    urls = "".join(f"<url><loc>{site}{path}</loc></url>\n" for path in pages if path not in ("/404", "/access"))
    generated.update({
        "_headers": "/*\n" + "".join(f"  {key}: {value}\n" for key, value in HEADERS.items()),
        "robots.txt": f"User-agent: *\nAllow: /\nSitemap: {site}/sitemap.xml\n",
        "sitemap.xml": f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n',
    })
    if set(files) | set(generated) != FILES or any(p.is_symlink() for p in files.values()):
        raise ValueError("Unexpected demo inventory")
    return {n: p.read_bytes() for n, p in files.items()} | {n: s.encode() for n, s in generated.items()}


def verify(root, site):
    expected = contents(site)
    if root.is_symlink():
        raise ValueError("Unexpected demo directory")
    entries = {p.relative_to(root).as_posix(): p for p in root.rglob("*")}
    if (set(entries) != FILES | {"home"} or any(p.is_symlink() for p in entries.values())
            or any(not entries[n].is_file() or entries[n].read_bytes() != data for n, data in expected.items())):
        raise ValueError("Demo differs from the approved sources")


def package(site):
    # Never overlay a previous output or carry unrelated assets into a release.
    if OUTPUT.exists() or OUTPUT.is_symlink():
        raise ValueError("Build the demo in a clean checkout or move reports/demo aside first")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT.parent) as temporary:
        stage = Path(temporary) / "site"
        (stage / "home").mkdir(parents=True)
        for name, data in contents(site).items():
            (stage / name).write_bytes(data)
        verify(stage, site)
        stage.rename(OUTPUT)
    return OUTPUT
