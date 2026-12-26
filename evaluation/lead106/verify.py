"""Fast CI contract for cutoff attribution and the two-clock production policy."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json

from enterprise import freshness
from .cutoffs import run


def main():
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    rows = run()
    misses = [r for r in rows if r["outcome"] == "miss"]
    assert Counter(r["cause"] for r in misses) == {
        "Quiet projection": 5, "Alternative only": 31, "No path over": 24}
    assert sum(r["prior_signal"] is not None for r in misses) == 26
    assert sum(r["close"] - r["limit"] for r in misses) == 79624352400
    assert sum(r["lead"] >= 3 for r in rows if r["outcome"] == "hit") == 12
    # Freeze ordered case identity and classification, not incidental UI copy.
    results = [[r[k] for k in ("id", "outcome", "cause", "crossing", "prior_signal", "first_daily")]
               for r in rows]
    digest = sha256(json.dumps(results).encode()).hexdigest()
    assert digest == "94c7ce19c6bb95dc7632be557d6bda225937db01d90c4b91613cd583538d5496", digest
    noon = datetime(2028, 2, 14, 12, tzinfo=timezone.utc)
    base = dict(interval=1440, start="2028-02-14", end="2028-03-14")
    for minute in range(1440):
        slot = f"{minute//60:02d}:{minute%60:02d}"
        policy = freshness.with_export_time(base | dict(export_time=slot), noon, {})
        read = freshness.next_read(policy, noon, "")
        usual = noon + timedelta(days=1)
        assert noon < read <= usual
        assert freshness.next_check(policy, noon) == usual
        if read < usual:
            assert freshness.next_check(policy, read) == freshness.next_read(policy, read, base["start"]) == usual
    print("138 frozen outcomes and 1,440 extra read times passed.")


if __name__ == "__main__":
    main()
