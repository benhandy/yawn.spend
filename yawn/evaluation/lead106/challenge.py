"""Rejected development rule. Never imported by the monitor."""
from collections import Counter
from datetime import date
from fractions import Fraction
from unittest.mock import patch

from enterprise import watch_priority
from evaluation.reliability88.replay import measure, streams

original = watch_priority._signal


def strong_week(policy, result):
    days = (date.fromisoformat(result["through"]) - date.fromisoformat(policy["start"])).days + 1
    if 7 <= days < 10:
        floor = min(Fraction(s["exact"]) for s in result["scenarios"])
        if floor * 100 >= 115 * Fraction(policy["limit"]):
            return True, "Experimental early review."
    return original(policy, result)


def run():
    counts = Counter()
    for record in streams():
        baseline = measure(record, 3)
        with patch.object(watch_priority, "_signal", strong_week):
            candidate = measure(record, 3)
        a, b = baseline["projections"], candidate["projections"]
        counts["streams"] += 1
        counts["earlier"] += int(bool(a and b and b[0] < a[0] and baseline["final"] is not None))
        counts["extra_false_cycles"] += int(candidate["after"] == "investigate") - int(
            baseline["after"] == "investigate")
        counts["extra_repeats"] += max(0, len(b)-1) - max(0, len(a)-1)
    return dict(counts)


if __name__ == "__main__":
    print(run())
