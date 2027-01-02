"""Post-run consistency checks. Run in a preserved replay directory."""
import json
from pathlib import Path

for split in ("validation", "holdout"):
    rows = json.loads(Path(split + "-candidate.raw").read_bytes())
    old = json.loads(Path(split + "-baseline.raw").read_bytes())
    report = json.loads(Path(split + ".json").read_bytes())
    index = {x["id"]: x for x in rows}
    for x, original in zip(rows, old, strict=True):
        assert x["id"] == original["id"]
        x["first"]["baseline"] = original["first"].get("action", x["stop"])
        if x["family"] == "twin_shock":
            pair = index[x["id"].replace("shock", "flat")]
            for mode in ("action", "visible", "notice", "forecast"):
                assert min(x["stop"], pair["first"].get(mode, x["stop"])) == min(
                    x["stop"], x["first"].get(mode, x["stop"]))
        if x["family"] == "hard_limit":
            assert not x["crossing"]
    exposure = sum(max(0, x["total"] - x["cap"]) for x in rows)
    for hours, data in report["windows"].items():
        for key, counts in data.items():
            assert sum(counts.get(f + "_cents", 0) for f in ("useful", "late", "missed")) == exposure
            useful = sum(bool(x["crossing"]) and x["first"].get(key, x["stop"])
                         < x["stop"] - int(hours)*60 - x["delivery"] for x in rows)
            assert useful == counts.get("useful", 0)
    print(split, len(rows), "cycles checked")
