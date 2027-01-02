"""Check every eligible daily layout against actual client preflight, without a server."""
from base64 import b64encode
import json
from pathlib import Path
import subprocess

from enterprise import preflight
from .panel import cases


def verify():
    source = Path(__file__).resolve().parents[1] / "blind_browser.cjs"
    sample = [case for split in ("main", "holdout") for case in cases(split)
              if case.kind == "daily" and case.expected is not None]
    payload = [dict(ext="csv", body=b64encode(case.raw).decode()) for case in sample]
    result = subprocess.run(["node", str(source)], check=True, text=True, stdout=subprocess.PIPE,
                            input=json.dumps(dict(files=payload, rules=preflight.RULES)))
    signals = json.loads(result.stdout)
    bad = [item.id for item, signal in zip(sample, signals, strict=True) if signal != "daily"]
    print(f"{len(sample)-len(bad)}/{len(sample)} eligible daily files routed. Misses: {bad}")
    return not bad


if __name__ == "__main__":
    raise SystemExit(not verify())
