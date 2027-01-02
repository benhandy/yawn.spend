"""Disposable benchmark for the isolated reader. Run on macOS or Linux."""
from decimal import Decimal
import json
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from enterprise import parser
from enterprise.full_history import page_rows
from .samples import azure, write


def run(n, path):
    write(path, azure(n))
    size = path.stat().st_size
    with path.open("rb") as upload:
        upload.size = size
        start = monotonic()
        result = parser.full(upload)
        elapsed = monotonic()-start
    cents = [0, 0, 0]
    seen = 0
    for block in result["pages"]:
        for row in page_rows(block):
            assert row[0] == seen + 2
            amount = seen % 67 * 100 + seen % 100
            assert Decimal(row[5])*100 == amount
            cents[seen % 90 // 30] += amount
            seen += 1
    assert seen == result["count"] == n
    for key, expected in zip(("ai", "other", "unknown", "total"), [*cents, sum(cents)]):
        assert Decimal(result[key])*100 == expected
    rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    print(dict(rows=n, bytes=size, seconds=round(elapsed, 3),
               child_peak_bytes=rss if sys.platform == "darwin" else rss*1024,
               projected_json_bytes=len(json.dumps(result)), total=result["total"], ai=result["ai"]))


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        for rows in (1000, 10000, 100000):
            run(rows, Path(folder)/"fictional.csv")
