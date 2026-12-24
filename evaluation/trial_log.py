"""Local, aggregate-only trial worksheet. No identifiers, financial fields or uploads."""
from collections import defaultdict
import csv
from pathlib import Path
from statistics import median
import sys

# A worksheet belongs to one trial only. Time is measured by an observer or test harness.
SOURCES = ("synthetic", "observed", "self_report")
TIMED = ("onboarding", "acceptance", "first_result", "first_warning", "investigation",
         "acknowledgement", "resolution", "correction", "lead")
BINARY = ("first_attempt", "unassisted", "return", "cycle_complete", "reconciled",
          "false_alarm", "repeat_investigation")
REPORTED = ("understood", "useful", "confident", "continue", "consider_payment")
HEADER = ["source", "cycle", "metric", "value"]


def summarize(stream):
    reader = csv.reader(stream, strict=True)
    if next(reader, []) != HEADER:
        raise ValueError("Use the four worksheet columns in order.")
    groups = defaultdict(list)
    for i, row in enumerate(reader, 2):
        if len(row) != 4 or i > 10001:
            raise ValueError(f"Check worksheet row {i}.")
        source, cycle, name, value = row
        if (source not in SOURCES or cycle not in ("1", "2")
                or name not in TIMED + BINARY + REPORTED
                or (name in REPORTED) != (source == "self_report")
                or not value.isascii() or not value.isdigit() or len(value) > 8
                or name not in TIMED and value not in ("0", "1")):
            raise ValueError(f"Unsupported category or value at row {i}.")
        groups[source, cycle, name].append(int(value))
    for (source, cycle, name), values in sorted(groups.items()):
        measure = (f"median {median(values)} seconds, n={len(values)}" if name in TIMED
                   else f"{sum(values)}/{len(values)} yes")
        yield f"{source} · cycle {cycle} · {name} · {measure}"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Supply a single local worksheet path.")
    path = Path(sys.argv[1])
    if not path.is_file() or path.stat().st_size > 512000:
        raise SystemExit("Use one worksheet up to 512 KB.")
    try:
        with path.open(encoding="utf-8", newline="") as sheet:
            for line in summarize(sheet):
                print(line)
    except (ValueError, csv.Error):
        raise SystemExit("Check worksheet categories, values and format.") from None
