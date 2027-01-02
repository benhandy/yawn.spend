"""Replay explicitly supplied public examples. No fetch, credentials or provider data in Git.

Run against a private local directory as described in docs/analyzer/browser-scale.md.
The original wrapper, a verbatim body slice, and rendered documentation examples
are different forms of evidence. None constitute a matched customer pair.
"""
from argparse import ArgumentParser
from decimal import Decimal
from hashlib import file_digest, sha256
from html import unescape
import json
from pathlib import Path
import re
from zipfile import ZipFile

from browserdesk.test_engine import review, source
from browserdesk.test_verified_intake import AZURE

# Pin the selected example blocks independently of HTML navigation and styling.
EXAMPLES = [
    ("openai-costs.html", "grouped", "a10211ea62cce2fcb25a902a8299ae86717e50ad330600160408a844b811784b", None),
    ("openai-costs.html", "daily", "c78d3c276c55ca876cb79467b68981b0bebafe3266dd2bbcf0ec1a0016558b3a", "0.054"),
    ("openai-costs.html", "daily-api", "84fabf21d9b44fd49329158cad74c86f4980e02472bf0bf997f46a94d6c7d49a", "0.054"),
    ("claude-costs.html", "usage-page", "b39b8e223a2be18315eeebaae02a5e20af59b1fb646a82c597c96d314b043629", None),
    ("aws-dataexports.html", "manifest-only", "524490a821de4f4c7b845713eecd7e948d5e0a01f55f8ab6f93f769d9956c1cc", None),
]
INVOICE = "4e07e8dca570988ae51c41bccd42b5929670686219731048c8499ae8d423bb00"
ARCHIVE = "d7769d9e759b5968a68affcb364235ad938a705168c546ab86cad5bbb27ff607"


def examples(folder):
    for filename, name, expected, price in EXAMPLES:
        doc = (folder / filename).read_text("utf-8")
        for block in re.findall(r"<pre\b[^>]*>(.*?)</pre>", doc, re.S):
            text = unescape(re.sub("<[^>]*>", "", block)).encode()
            if sha256(text).hexdigest() == expected:
                yield name, text, price, "published HTML example"
                break
        else:
            raise ValueError(f"{name} changed or missing. Review the new example before updating expectations.")
    raw = (folder / "microsoft-invoice.json").read_bytes()
    if sha256(raw).hexdigest() != INVOICE:
        raise ValueError("Microsoft invoice fixture changed.")
    yield "api-wrapper", raw, None, "original specification example"
    text = raw.decode()
    start = text.index("{", text.index('"body"'))
    _, end = json.JSONDecoder().raw_decode(text, start)
    yield "rebill", text[start:end].encode(), None, "verbatim response body"


def run(folder):
    results = []
    for name, raw, expected, kind in examples(folder):
        if name in ("api-wrapper", "rebill"):
            # An unrelated synthetic control lets the reader reach invoice validation.
            # Even a permissive reader must never create a financial match here.
            result = review(source((AZURE / "azure.csv").read_bytes()), invoice=source(raw, "json"))
            reason = "wrapper" if name == "api-wrapper" else "Rebilling"
            if reason not in result.get("error", ""):
                raise AssertionError((name, result.get("error")))
        else:
            result = review(source(raw, "json"))
        if result["ok"] != (expected is not None):
            raise AssertionError(name)
        amount = None
        if result["ok"]:
            bill = result["bills"][0]
            amount = bill["total"]
            if (Decimal(amount) != Decimal(expected) or bill["start"] != "2026-12-17" or
                    bill["end"] != bill["start"] or bill["checked"] or bill["invoiceEligible"]):
                raise AssertionError(name)
        results.append(dict(test=name, kind=kind, sha256=sha256(raw).hexdigest(), bytes=len(raw),
                            amount=amount, hold=result.get("error")))
    archive = folder / "microsoft-ea-v15.zip"
    with archive.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != ARCHIVE:
            raise ValueError("Microsoft toolkit archive changed.")
    with ZipFile(archive) as bundle:
        for entry in bundle.infolist():
            # Microsoft identifies its demo archive as structure examples only.
            # Do not derive any amounts from it or assume that EA is MCA.
            with bundle.open(entry) as stream:
                digest = file_digest(stream, "sha256").hexdigest()
            results.append(dict(test=entry.filename, kind="original toolkit file", bytes=entry.file_size,
                                sha256=digest, disposition="outside single CSV allowance" if
                                entry.file_size > 4_000_000 else "reservation data outside supported scope"))
    return results


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(json.dumps(run(parser.parse_args().folder), indent=2))
