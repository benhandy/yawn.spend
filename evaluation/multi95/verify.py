"""Score against the frozen panel. Any unsafe acceptance fails this command."""
from decimal import Decimal
from pathlib import Path
import re

from .panel import cases, fingerprint


def score(compare):
    counts = {"exact": 0, "correct_hold": 0, "false_hold": 0, "unsafe": 0, "wrong": 0, "error": 0}
    failures = []
    for name, invoice, usage, expected in cases():
        try:
            result = compare(invoice, usage)
        except ValueError as exc:
            kind = "correct_hold" if expected is None else "false_hold"
            detail = str(exc)
        except Exception as exc:
            kind = "error"
            detail = repr(exc)
        else:
            if expected is None:
                kind = "unsafe"
            elif isinstance(result, dict) and all(
                isinstance(result.get(k), str) and re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", result[k])
                and Decimal(result[k]) == Decimal(v) for k, v in expected.items()
            ):
                kind = "exact"
            else:
                kind = "wrong"
            detail = "unexpected comparison or invalid numbers"
        counts[kind] += 1
        if kind not in ("exact", "correct_hold"):
            failures.append((name, kind, detail))
    for failure in failures:
        print(*failure)
    print("Azure monthly technical evaluation", counts)
    return int(bool(failures))


def main():
    if fingerprint() != Path(__file__).with_name("SHA256").read_text().strip():
        raise SystemExit("Panel changed. Preserve the original evaluation.")
    from enterprise.azure_invoice import compare
    return score(compare)


if __name__ == "__main__":
    raise SystemExit(main())
