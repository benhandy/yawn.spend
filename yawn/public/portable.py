"""Build a file-openable review from the standalone site's approved assets."""
from base64 import b64encode
from hashlib import sha256

from .build import ROOT, SCRIPTS, STYLES
from .demo import contents
from .surface import Links


def encode(data):
    return b64encode(data).decode("ascii")


def digest(text):
    return "'sha256-" + encode(sha256(text.encode()).digest()) + "'"


def render():
    files = contents("https://demo.studio.test")
    html = files["review.html"].decode()
    article = html[html.index('<article class="review">'):html.index('<section id="more">')] + "</article>"
    # In HTML an adjacent cell closes its predecessor. Keep every value and
    # heading while avoiding thousands of redundant bytes in the offline file.
    article = article.replace("</td><td>", "<td>")
    for name in ("aster-enterprise.txt", "aster-return.txt"):
        article = article.replace(f'download href="/{name}"',
                                  f'download="{name}" href="data:text/plain;base64,{encode(files[name])}"')
    styles = "\n".join(files[path].decode() for path in ("home/home.css", "site.css", *STYLES))
    styles = styles.replace("/inter.woff2", "data:font/woff2;base64," + encode(files["inter.woff2"]))
    scripts = [files[path].decode() for path in SCRIPTS]
    policy = ("default-src 'none'; img-src data:; font-src data:; base-uri 'none'; form-action 'none'; "
              f"style-src {digest(styles)}; script-src " + " ".join(map(digest, scripts)))
    mark = "data:image/svg+xml;base64," + encode(files["mark.svg"])
    page = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Aster Studio · Interactive review · yawn.spend</title>
<link rel="icon" href="{mark}">
<style>{styles}</style>
</head><body>
<header><span class="brand"><img src="{mark}" width="29" height="28" alt="">yawn.spend</span>
<span>Offline demo</span></header>
<main>{article}</main>
{''.join('<script>' + code + '</script>' for code in scripts)}
</body></html>"""
    audit = Links(portable=True)
    audit.feed(page)
    for _, link in audit.links:
        if not (link.startswith("data:") or (link.startswith("#") and link[1:] in audit.ids)):
            raise ValueError("Unexpected link in portable review")
    return page.encode()


if __name__ == "__main__":
    path = ROOT / "reports/yawn-spend.html"
    path.parent.mkdir(exist_ok=True)
    if path.is_symlink():
        raise ValueError("Choose a regular output file")
    path.write_bytes(render())
    print(path)
