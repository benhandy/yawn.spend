"""Diagnostic only. What if the first projected risk always interrupted the owner?"""
import json
from collections import Counter

from enterprise.watch_priority import transition
from evaluation.reliability88.replay import measure
from .compare import MODES, summary
from .panel import cases


def first_projection(old, policy, result, corrected):
    state = transition(old, policy, result, corrected)
    first = result["status"] == "projected" and not old.get("observed")
    if first and not state["notice"]:
        state.update(notice="Diagnostic only", review_open=True, actionable=True,
                     outlook_seen=result["outlook_risk"])
    state["observed"] = first or old.get("observed", False)
    return state


def ceiling(seed):
    output = {}
    for mode in MODES:
        rows = [measure(r, 3, first_projection) for r in cases(seed) if r["mode"] == mode]
        output[mode] = dict(summary(rows), unavailable=Counter(
            r["family"] for r in rows if r["final"] is not None and r["after"] != "advance"))
    return output


if __name__ == "__main__":
    print(json.dumps(dict(first=ceiling(3240021), confirmation=ceiling(519909995)), indent=2))
