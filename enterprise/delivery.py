"""Read a set as one stream, retaining file coordinates across repeated headers."""
import codecs
import csv
from hashlib import sha256
import zipfile
import zlib

from evidence.ingest import check
from . import delivery_manifest as manifests
from .delivery_files import CORRUPT, Expansion, Part, select


def records(plan, sources, columns):
    headers = None
    cursor = 2
    expansion = Expansion()
    hashes = set()
    for part, expected in plan:
        digest = part.sha()
        check(digest not in hashes, "Two report parts contain the same file. No charges were counted.")
        hashes.add(digest)
        encoding = part.encoding()
        reader = csv.reader(codecs.iterdecode(expansion.lines(part), "utf-8-sig"), strict=True)
        first = next(reader, [])
        check(first and reader.line_num == 1, "Each part needs its original single-line CSV heading.")
        if headers is None:
            check(columns is None or first == columns, "The CUR headings differ from the manifest columns.")
            headers = first
            yield first
        check(headers == first, "Report columns changed between parts. Choose one report version.")
        start = cursor
        for row in reader:
            check(reader.line_num == cursor - start + 2, "Check wrapped CSV rows in this delivery.")
            yield row
            cursor += 1
        count = cursor - start
        check(count and (expected is None or count == expected),
              "Empty part or row count differs from the manifest. Request a fresh delivery.")
        sources.append(dict(name=part.name, member=part.member, encoding=encoding, digest=digest,
                            size=part.size, expanded=part.expanded, first=start, count=count))


def read(source, name, accumulate, limit):
    size = source.seek(0, 2)
    check(0 < size <= limit, "Choose one delivery up to 160 MB.")
    try:
        digest = Part("", source, 0, size).sha()
        meta, plan = manifests.plan(select(source, size, name))
        sources = []
        columns = meta.pop("columns", None) if meta else None
        result = accumulate(records(plan, sources, columns), digest)
        manifests.verify(meta, result)
        result.update(sources=sources, manifest=meta)
        return result
    except (UnicodeError, csv.Error):
        raise ValueError("Check CSV quoting and UTF-8 encoding.") from None
    except (zlib.error, EOFError, zipfile.BadZipFile, NotImplementedError, LookupError, RecursionError):
        raise ValueError(CORRUPT) from None
