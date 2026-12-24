"""Compare cycle JSON from two priority_replay runs on identical data."""
import json
from pathlib import Path
from statistics import median
import sys


def leads(records):
    return {key: row["over"] - row["notices"][0] for key, row in records.items()
            if row["over"] is not None and row["notices"]}


def score(records):
    hits = leads(records)
    false = sum(row["over"] is None and bool(row["notices"]) for row in records.values())
    repeats = sum(max(0, len(row["notices"]) - 1) for row in records.values())
    return len(hits), false, repeats, median(hits.values())


if __name__ == "__main__":
    base, candidate = [json.loads(Path(path).read_bytes()) for path in sys.argv[1:]]
    for data in (base, candidate):
        data["pooled"] = data["validation"] | data["holdout"]
    for split, prior in base.items():
        after = candidate[split]
        assert prior.keys() == after.keys() and all(prior[k]["over"] == after[k]["over"] for k in prior)
        old, new = leads(prior), leads(after)
        delay = [old[k] - new[k] for k in old.keys() & new.keys()]
        print(split, score(prior), score(after), "median paired delay", median(delay),
              "lost", sorted(old.keys() - new.keys()), "gained", sorted(new.keys() - old.keys()))
