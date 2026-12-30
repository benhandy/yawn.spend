"""Check one retained review in an owner export against the original parsed evidence."""
from hashlib import sha256
import json
import struct
import zipfile
import zlib

from . import custody
from .full_history import page_rows


def inspect(archive, workspace, review, report, invoice, pages):
    names = archive.namelist()
    custody.require(len(names) == len(set(names)) and
                    all(i.orig_filename == i.filename and i.compress_type == zipfile.ZIP_DEFLATED
                        for i in archive.infolist()),
                    "Repeated or ambiguous archive member.")
    custody.require(sum(i.file_size for i in archive.infolist()) <= 512_000_000 and
                    archive.getinfo("manifest.json").file_size <= 2_000_000, "Oversized archive.")
    meta = custody.loads(archive.read("manifest.json"))
    inventory = meta["files"]
    custody.require(meta["schema"] == "yawn.monthly.v1" and meta["currency"] == "USD" and
                    type(meta["workspace"]) is int and meta["workspace"] == workspace and
                    set(names) == set(inventory) | {"manifest.json"} and "manifest.json" not in inventory,
                    "Archive inventory or workspace differs.")

    def read(path, *, rows=False):
        info = archive.getinfo(path)
        custody.require(rows or info.file_size <= 16_000_000, "Oversized review record.")
        digest = sha256()
        size = 0
        with archive.open(path) as member:
            while block := member.read(65536):
                size += len(block)
                digest.update(block)
        control = {"bytes": size, "sha256": digest.hexdigest()}
        custody.require(custody.canonical(inventory[path]) == custody.canonical(control),
                        "Archive member differs from its manifest.")
        return control

    ref = f"reviews/{review}/"
    evidence = ref + "evidence.json"
    review_hash = read(evidence)["sha256"]
    row = custody.loads(archive.read(evidence))
    custody.require(type(row["id"]) is int and row["id"] == review and
                    type(row["watch_id"]) is int and row["watch_id"] == workspace and
                    row["provider"] == report["provider"] and row["month"] == report["start"] and
                    type(row["revision"]) is int and row["revision"] > 0,
                    "Retained review scope differs.")
    # The envelope hash can differ when files arrived in another order or the
    # invoice was added later. Compare all constituent hashes and report facts.
    def facts(summary):
        return {k: v for k, v in summary.items() if k not in {"digest", "comparison", "reconciliation_version"}}

    custody.require(custody.canonical(facts(row["summary"])) == custody.canonical(facts(report)) and
                    custody.canonical(row["invoice"]) == custody.canonical(invoice),
                    "The original costs or invoice differ from this saved revision.")
    control = read(ref + "rows.jsonl", rows=True)
    digest = sha256()
    for page in pages:
        for entry in page_rows(page):
            digest.update((json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n").encode())
    custody.require(control["sha256"] == digest.hexdigest(), "The retained rows differ from this delivery.")
    return dict(review=review, revision=row["revision"], rows_sha256=control["sha256"],
                evidence_sha256=review_hash)


def verify(path, workspace, review, report, invoice, pages):
    # Read only the application's bounded, ordinary single-disk ZIP. No extraction.
    try:
        with custody.regular(path, 520_000_000) as (stream, size):
            stream.seek(-22, 2)
            magic, disk, start, here, count, length, pos, comment = struct.unpack("<4s4H2IH", stream.read(22))
            custody.require(magic == b"PK\x05\x06" and disk == start == comment == 0 and
                            1 <= here == count <= 5000 and length <= 2_000_000 and pos + length + 22 == size,
                            "Check the monthly archive directory.")
            with zipfile.ZipFile(stream) as archive:
                custody.require(len(archive.infolist()) == count, "Archive inventory differs.")
                return inspect(archive, workspace, review, report, invoice, pages)
    except (OSError, AttributeError, KeyError, zlib.error, struct.error,
            zipfile.BadZipFile, LookupError, EOFError):
        raise custody.Hold("Check the owner ZIP, workspace number and saved review number.") from None
