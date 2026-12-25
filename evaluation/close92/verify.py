"""Replay the frozen independent evidence pairs against the source contract."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from enterprise.close_math import compare


def run():
    raw = Path(__file__).with_name("panel.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "00d2f2497f3b1d36b6fd9b82e2f82b7c0b313f92a7364c9e26de45ebe16f908b"
    panel = json.loads(raw)
    assert len({x["id"] for x in panel}) == len(panel) == 92
    failed = 0
    for case in panel:
        try:
            result = compare(case["usage"], case["statement"])
            outcome, detail = result["outcome"], result["difference"]
        except ValueError as exc:
            outcome, detail = "hold", str(exc)
        if outcome != case["expected"] or (outcome != "hold" and Fraction(detail) != Fraction(case["difference"])):
            failed += 1
            print(case["id"], case["scenario"], case["expected"], outcome, detail)
    print(f"{len(panel)-failed}/{len(panel)} paired decisions correct")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions.")
    run()
