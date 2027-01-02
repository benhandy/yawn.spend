"""Opt-in size rejection probes. Never attempt to save an oversized original."""
import gzip
from hashlib import sha256
import json
import resource
import shutil
import sys
import tempfile
from time import monotonic

from enterprise import parser
from pilot.finance import Hold
from .corpus import azure


def probe(size):
    if shutil.disk_usage(tempfile.gettempdir()).free < 1_000_000_000:
        raise RuntimeError("Keep at least 1 GB free for the probe.")
    start = monotonic()
    with tempfile.NamedTemporaryFile(suffix=".csv.gz") as upload:
        azure("Mosaic", 4, size, destination=upload)
        upload.flush()
        upload.size = upload.tell()
        generated = monotonic()
        h = sha256()
        upload.seek(0)
        while block := upload.read(1 << 20):
            h.update(block)
        expanded = lines = 0
        upload.seek(0)
        with gzip.GzipFile(fileobj=upload, mode="rb") as stream:
            while block := stream.read(1 << 20):
                expanded += len(block)
                lines += block.count(b"\n")
        # This fixture has exactly one physical line per charge, plus the header.
        if lines != size + 1:
            raise RuntimeError("Probe row count differs.")
        verified = monotonic()
        try:
            parser.full(upload, local=True)
        except Hold as exc:
            elapsed = monotonic() - verified
            if ("160 MB" if upload.size > 160_000_000 else "expansion limit") not in str(exc):
                raise
            divisor = 2**20 if sys.platform == "darwin" else 1024
            print(json.dumps(dict(records=size, expanded_bytes=expanded, source_sha256=h.hexdigest(),
                      upload_bytes=upload.size, fixture_s=round(generated-start, 3),
                      control_s=round(verified-generated, 3), refusal_s=round(elapsed, 3),
                      app_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/divisor, 2),
                      child_mib=round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss/divisor, 2),
                      refusal=str(exc)), sort_keys=True), flush=True)
        else:
            raise RuntimeError("An oversized delivery was accepted.")


if __name__ == "__main__":
    for rows in (5_000_000, 10_000_000):
        probe(rows)
