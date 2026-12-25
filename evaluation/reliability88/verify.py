"""Reproduce the complete panel, fail on drift and optionally emit cycle-level evidence."""
import argparse
import hashlib
import json
from pathlib import Path

from evaluation.intermittent89.baseline import transition as released
from .replay import measure, streams, summarize


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def run(rule=released):
    panel = list(streams())
    assert len(panel) == 960
    scores = {"streams_sha256": digest(panel)}
    rows = []
    for lead in (3, 7):
        group = [measure(r, lead, rule) for r in panel]
        scores[str(lead)] = summarize(group)
        rows.extend(group)
    scores["outcomes_sha256"] = digest(rows)
    return scores, rows


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so financial assertions are enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, help="Write a new per-stream JSONL file")
    args = parser.parse_args()
    scores, rows = run()
    if args.audit:
        with args.audit.open("x", encoding="utf-8") as out:
            for row in rows:
                print(json.dumps(row, sort_keys=True), file=out)
    if scores != json.loads(Path(__file__).with_name("expected.json").read_text()):
        raise SystemExit("Warning replay changed. Review the paired evidence.\n" + json.dumps(scores, indent=2))
    print("Passed 960 synthetic streams × 2 settings across 160 matched histories.")
