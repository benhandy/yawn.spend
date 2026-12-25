"""Score all frozen cases through the same envelope used by the browser."""
from collections import Counter
from decimal import Decimal
import io
import json
from pathlib import Path

from enterprise.delivery_files import MAGIC
from enterprise.full_bill import stream
from .panel import cases, digest


def pack(files):
    info = [[name, len(raw)] for name, raw in files.items()]
    return MAGIC + json.dumps(info, separators=(",", ":")).encode() + b"\n" + b"".join(files.values())


def main():
    assert digest() == Path(__file__).with_name("SHA256").read_text().strip()
    counts = Counter()
    for name, files, expected in cases():
        try:
            result = stream(io.BytesIO(pack(files)))
        except ValueError as exc:
            if expected is None:
                counts["held"] += 1
            else:
                print(name, "false-hold", exc)
                counts["false-hold"] += 1
            continue
        if expected is None:
            counts["unsafe"] += 1
            print(name, "unsafe")
            continue
        wrong = [k for k, v in expected.items() if type(result[k]) is not type(v) or (
            Decimal(result[k]) != Decimal(v) if k in ("total", "ai", "unknown", "other", "exception")
            else result[k] != v)]
        if (bool(result["manifest"]) != (len(files) > 1) or
                len(result["sources"]) != (len(files)-1 if len(files) > 1 else 1)
                or sum(p["count"] for p in result["sources"]) != expected["count"]):
            wrong.append("membership")
        if wrong:
            print(name, "wrong", wrong)
            counts["wrong"] += 1
        else:
            counts["comparable" if expected["comparable"] else "reported"] += 1
    print(counts)
    return int(counts != Counter(held=1008, comparable=440, reported=280))


if __name__ == '__main__':
    raise SystemExit(main())
