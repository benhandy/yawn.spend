"""Check for drift separately from whether the release met its research target."""
import json
from pathlib import Path

from enterprise.watch_priority import transition
from evaluation.reliability88.verify import run as development
from .compare import MODES, run


def verify():
    if not __debug__:
        raise SystemExit("Use normal Python with assertions enabled.")
    expected = json.loads(Path(__file__).with_name("expected.json").read_text())
    assert development(transition)[0]["outcomes_sha256"] == expected["development"]
    print("Live policy matched 1,920 development outcomes.")
    for name in ("retest", "confirmation"):
        result, _ = run(confirmation=name == "confirmation")
        for mode in MODES:
            group = result[mode]
            metrics = group["candidate"]
            print(name, mode, f"{metrics['advance']}/{metrics['overruns']} early,",
                  metrics["repeats"], "repeats, combined target", group["target"])
            assert group["lost"] == 0
        if result != expected[name]:
            raise SystemExit("Intermittent warning outcome drift. Review both policies.\n"
                             + json.dumps(result, indent=2))
    print("Matched both 800-stream cohorts. This checks reproducibility only.")


if __name__ == "__main__":
    verify()
