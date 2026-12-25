"""Reproducible single-stream workload. Generate in a disposable output directory."""
import csv
import gzip
from pathlib import Path
import resource
import sys
import time

from enterprise import full_history, parser
from evaluation.full96.samples import azure


def generate(path, count):
    cents = direct = 0
    with gzip.open(path, "wt", newline="", compresslevel=3) as f:
        writer = csv.writer(f, lineterminator="\n")
        rows = azure(count)
        writer.writerow(next(rows))
        for i, row in enumerate(rows):
            value = i % 67 * 100 + i % 100
            cents += value
            if i // 30 % 3 == 0:
                direct += value
            row[14] += "-" + "x" * (i // 30 % 37)
            writer.writerow(row)
    return cents, direct


def main(directory):
    for count in (1000, 10000, 100000, 250000, 500000, 1000000):
        path = directory / f"workload{count}.csv.gz"
        cents, direct = generate(path, count)
        start = time.monotonic()
        with path.open("rb") as f:
            f.size = path.stat().st_size
            try:
                result = parser.full(f, local=True)
            except (ValueError, RuntimeError) as exc:
                print(count, "held", str(exc), round(time.monotonic()-start, 3))
                if count <= 500000:
                    raise
                continue
        assert count <= 500000 and result["count"] == count
        assert full_history.page_rows(result["pages"][-1])[-1][0] == count+1
        assert result["total"] == f"{cents//100}.{cents%100:02d}".rstrip("0").rstrip(".")
        assert result["ai"] == f"{direct//100}.{direct%100:02d}".rstrip("0").rstrip(".")
        print(count, f.size, result["sources"][0]["expanded"], round(time.monotonic()-start, 3),
              resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss, sum(map(len, result["pages"])),
              result["total"], result["ai"], flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
