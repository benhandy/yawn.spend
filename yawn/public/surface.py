"""Shared build-time constraints for the fictional site and the local preview."""
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRIEFS = {"aster.txt", "aster-enterprise.txt", "aster-return.txt"}


def checked_source(path):
    """Reject symlinks in any component, including template and asset directories."""
    if not path.is_relative_to(ROOT) or path.resolve() != path or not path.is_file():
        raise ValueError(f"Unexpected public source: {path.name}")
    return path


class Links(HTMLParser):
    def __init__(self, *, portable=False):
        super().__init__()
        self.portable = portable
        self.links = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if (tag in {"form", "textarea", "select", "iframe", "object", "embed", "base"}
                or any(key.startswith("on") for key in values)
                or (tag == "script" and "src" not in values and not self.portable)
                or (tag == "input" and values.get("type") != "range")
                or {"contenteditable", "formaction", "ping", "srcset", "srcdoc"} & values.keys()
                or (tag == "meta" and (values.get("http-equiv") or "").lower() == "refresh")
                or len(values) != len(attrs)):
            raise ValueError("Unexpected input or markup on a public page")
        if "id" in values:
            self.ids.add(values["id"])
        for key in ("src", "href", "action", "poster"):
            if key in values:
                kind = "canonical" if tag == "link" and values.get("rel") == "canonical" else tag
                self.links.append((kind, values[key] or ""))


def validate(pages, assets, site, destinations=()):
    """Only anchors may leave this public build. Match complete destinations."""
    external = {"https://github.com/benhandy/yawn.spend", *destinations}
    allowed = set(assets) | BRIEFS
    for path, page in pages.items():
        for tag, url in page.links:
            if tag == "a" and url in external:
                continue
            if tag == "canonical":
                if site and url == site + path:
                    continue
                raise ValueError(f"Unexpected canonical URL on {path}")
            target, _, anchor = url.partition("#")
            target = target or path
            if tag == "a" and target in pages and (not anchor or anchor in pages[target].ids):
                continue
            if target.startswith("/") and not anchor and target[1:] in allowed:
                continue
            raise ValueError(f"Unexpected link on {path}: {url}")
