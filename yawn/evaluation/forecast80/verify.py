"""Fast release check without repeating validation or re-opening the blind experiment."""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def check_hashes():
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, ROOT / "generate.py"], cwd=tmp, check=True)
        for manifest in ("SHA256SUMS", "RESULTS.sha256"):
            for line in (ROOT / manifest).read_text().splitlines():
                expected, file = line.split()
                path = (Path(tmp) if file.endswith(".jsonl") else ROOT) / file
                assert hashlib.sha256(path.read_bytes()).hexdigest() == expected, file


def check_split(split, size):
    result = json.loads((ROOT / f"{split}.json").read_text())
    checks = result["checks"]
    assert checks["businesses"] * 4 == checks["duplicates_dropped"] == size
    assert checks["twins"] * 32 == size
    assert (result["winner"], result["control"]) == ("pace_guard", "adaptive")
    winner = result["summary"][result["winner"]]
    for key, row in result["summary"].items():
        assert row["cycles"] == size
        assert row["breaches"] == winner["breaches"] == row["useful"] + row["missed"] + row["late"]
        assert row["false"] <= size - row["breaches"]
        assert row["missed_flexible"] <= row["flexible"]
        assert sum(row[k] for k in ("useful_cents", "missed_cents", "late_cents")) == sum(
            winner[k] for k in ("useful_cents", "missed_cents", "late_cents"))
        if key == result["winner"]:
            continue
        p = result["paired"][key]
        assert p["useful_delta"] == winner["useful"] - row["useful"]
        assert p["useful_delta"] == p.get("won", 0) - p.get("lost", 0)
        assert p["extra_false"] - p["avoided_false"] == winner["false"] - row["false"]
        assert sum(p.get(k, 0) for k in ("won", "lost", "both", "neither")) == row["breaches"]
    assert result["groups"]["hard/True"][result["winner"]]["breaches"] == 0
    for row in result["accuracy"].values():
        assert row["abstentions"] + row["groups"]["available"]["n"] == checks["days"]
    pair = result["paired"][result["control"]]
    assert len(result["discordant"]) == pair.get("won", 0) + pair.get("lost", 0)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    check_hashes()
    check_split("validation", 512)
    check_split("holdout", 2304)
    print("Forecast study seals, results and paired accounting verified.")
