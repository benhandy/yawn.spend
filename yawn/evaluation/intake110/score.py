"""Use frozen bytes and oracle answers, no parser-driven expected values."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile

if __name__ == "__main__":
    from django.conf import settings
    import django
    settings.configure(INSTALLED_APPS=["django.contrib.auth", "django.contrib.contenttypes", "enterprise"])
    django.setup()

from enterprise.watch_input import snapshot
from pilot.finance import parse
from .panel import cases


def score(split):
    folder = Path(__file__).parent
    for line in (folder / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        if sha256((folder / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError("Panel changed")
    counts, failures = Counter(), []
    for c in cases(split):
        try:
            value = snapshot(SimpleUploadedFile("bill.csv", c.raw), c.policy) if c.kind == "daily" else parse(c.raw, "csv")
        except ValueError:
            status = "held" if c.expected is None else "rejected"
        except Exception as exc:
            status = "crash_" + type(exc).__name__
        else:
            status = "unsafe" if c.expected is None else "exact" if value == c.expected else "wrong"
        counts[c.kind + "_" + status] += 1
        if status not in {"held", "exact"}:
            failures.append([c.id, status, c.reason])
    return dict(split=split, counts=dict(counts), failures=failures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=("main", "holdout"))
    report = score(parser.parse_args().split)
    print(json.dumps(report, indent=2))
    raise SystemExit(bool(report["failures"]))
