"""Strict totals, counts, classification and eligibility. Unhandled exceptions fail."""
from collections import Counter
from decimal import Decimal
from pathlib import Path
import re

from .panel import cases, digest


def score(read):
    counts = Counter()
    failures = 0
    for name, raw, expected in cases():
        detail = ""
        try:
            result = read(raw)
        except ValueError as exc:
            kind = "hold" if expected is None else "false-hold"
            detail = str(exc)
        except Exception as exc:
            kind = "error"
            detail = repr(exc)
        else:
            if expected is None:
                kind = "unsafe"
            else:
                wrong = []
                for k, v in expected.items():
                    value = result.get(k) if isinstance(result, dict) else None
                    if k in ("ai", "other", "unknown", "total"):
                        if not (isinstance(value, str) and re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", value)
                                and Decimal(value) == Decimal(v)):
                            wrong.append(k)
                    elif type(value) is not type(v) or value != v:
                        wrong.append(k)
                kind = "wrong" if wrong else ("eligible" if expected["comparable"] else "reported-only")
                detail = ",".join(wrong)
        counts[name.split("-")[0], kind] += 1
        if kind not in ("hold", "eligible", "reported-only"):
            failures += 1
            print(name, kind, detail)
    print("Technical cases", sum(counts.values()), dict(sorted(counts.items())))
    return int(bool(failures))


def main():
    if digest() != Path(__file__).with_name("SHA256").read_text().strip():
        raise SystemExit("Panel changed. Preserve the original evaluation.")
    from enterprise.full_bill import read
    return score(read)


if __name__ == "__main__":
    raise SystemExit(main())
