"""Run from one archived release. Read exactly one checkpoint before replying."""
from datetime import datetime
from hashlib import sha256
import json
import sys

from enterprise.watch_math import evaluate
from enterprise.watch_priority import transition


def step(old, policy, rows, at):
    if not old:
        old = dict(version=0, policy={}, result={}, rows=[], acknowledged=False,
                   note="", active=False, archived=False, notice="", delivery="", peak=0)
    today = datetime.fromisoformat(at).date()
    result = evaluate(policy, rows, today)
    corrected = old["rows"] != rows[:len(old["rows"])]
    duplicate = (policy, rows, result) == (old["policy"], old["rows"], old["result"])
    if not duplicate:
        state = transition(old, policy, result, corrected)
        original = old.get("original") or (dict(
            at=str(today), value=result["projected"], outlook=result["outlook"],
            outlook_exact=result["outlook_exact"], method=result["method"], limit=policy["limit"],
        ) if result["projected"] else {})
        action = "import" if rows != old["rows"] else "run" if old["policy"] else "create"
        state.update(policy=policy, rows=rows, result=result, note="", archived=False,
                     decision="", followup="", original=original, version=old["version"] + 1,
                     at=at, action=action, manual_accepted=at if action == "import" else old.get("manual_accepted", ""))
        old = state
    flags = [k for k in ("urgent", "response_due", "plan_risk", "plan_shortfall", "reached",
                          "exhausted", "delayed", "outlook_risk", "projected_risk") if result.get(k)]
    return old, dict(at=at, status=result["status"], corrected=corrected, duplicate=duplicate,
                     flags=flags, active=old["active"], actionable=old["actionable"],
                     notice="" if duplicate else old["notice"],
                     digest=sha256(json.dumps(result, sort_keys=True).encode()).hexdigest())


if __name__ == "__main__":
    previous = None
    for line in sys.stdin:
        reset, policy, rows, at = json.loads(line)
        previous, record = step(None if reset else previous, policy, rows, at)
        print(json.dumps(record, separators=(",", ":")), flush=True)
