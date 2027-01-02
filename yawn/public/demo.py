"""A closed, static Cloudflare Pages candidate. No account origin or API."""
from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory
import re

from .build import ALLOW, FILM, PAGES, ROOT, asset_paths, render
from .surface import Links, checked_source, validate

OUTPUT = ROOT / "reports/demo"
DEMO_PAGES = PAGES | {
    "trust": ("Trust and privacy", "How the fictional example works and what its figures can establish."),
    "access": ("Workspace access", "Explore three fictional bills or try the owner and reviewer roles locally."),
}
DIRECT_FILES = ALLOW | {"access.html", "robots.txt", "sitemap.xml", "_headers"}
CLIPS = {n for n in FILM if n.endswith((".mp4", ".webm"))}
FILES = DIRECT_FILES | {name + ".js" for name in CLIPS}
DIRECT_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; form-action 'none'; "
                               "object-src 'none'; base-uri 'none'; connect-src 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cache-Control": "public, max-age=0, must-revalidate",
}

CSP = "Content-Security-Policy"
HEADERS = DIRECT_HEADERS | {CSP: DIRECT_HEADERS[CSP] + "; media-src 'self' blob:"}


def policy(headers):
    return "/*\n" + "".join(f"  {key}: {value}\n" for key, value in headers.items())


def route(name):
    return "/" if name == "index" else "/" + name


# Only the fictional homepage leads to a sample instead of a file review.
HOME_COPY = (
    ("Upload a file to compare spending by provider. Trace each change back to the original charges.",
     "See what changed on a company’s AI bill and trace every dollar back to its source."),
    ("Start an analysis", "Explore a sample bill"),
)


def home_copy(html, *, sample):
    for original, example in HOME_COPY:
        before, after = (original, example) if sample else (example, original)
        if html.count(before) != 1:
            raise ValueError("Review the standalone homepage copy")
        html = html.replace(before, after)
    return html


def standalone(name, html, site):
    html = html.replace('class="primary" href="@app/login/"', 'class="primary" href="/review"')
    html = html.replace('href="@app/login/"', 'href="/access"')
    if name == "index":
        html = home_copy(html, sample=True)
        html = html.replace("<video muted", "<video data-whole-clip muted")
    else:
        # Restrict other pages further. Pages merges matching _headers rules,
        # so a second header just for / cannot relax default-src on the film.
        html = html.replace("<head>", '<head>\n<meta http-equiv="Content-Security-Policy" '
                            'content="media-src \'self\'">')
    if name == "review":
        html = html.replace("@start", '<p>Practice an import as the owner. Then switch to a read-only reviewer '
                            'and check the figures against the brief. The local demo uses fictional bills.</p>'
                            '<div class="actions"><a class="primary" href="/access#local">Run the local demo →</a>'
                            '<a href="/guide#formats">File guide</a><a href="/trust">Data handling</a></div>')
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


def contents(site):
    files, generated = render(None, site)
    pages = {}
    for name in DEMO_PAGES:
        html = generated[name + ".html"]
        if re.search(r"localhost|127\.0\.0\.1|@app|@start|/login/|/signup/|/verify/|/preview/", html):
            raise ValueError("Private destination in demo")
        page = pages[route(name)] = Links()
        page.feed(html)
    validate(pages, files, site)
    urls = "".join(f"<url><loc>{site}{path}</loc></url>\n" for path in pages if path not in ("/404", "/access"))
    generated.update({
        "_headers": policy(HEADERS),
        "robots.txt": f"User-agent: *\nAllow: /\nSitemap: {site}/sitemap.xml\n",
        "sitemap.xml": f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n',
    })
    if files != asset_paths() or set(generated) != DIRECT_FILES - files.keys():
        raise ValueError("Unexpected demo inventory")
    assets = {n: checked_source(p).read_bytes() for n, p in files.items()}
    # The selected encoding loads on demand. Raw downloads remain available
    # for the script-free fallback and archive verification.
    for name in CLIPS:
        assets[name + ".js"] = b'export default "' + b64encode(assets[name]) + b'";\n'
    return assets | {n: s.encode() for n, s in generated.items()}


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
