"""Matched commitments, schedule known at setup. Never provide future actuals to forecasts."""
import argparse
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path

from enterprise.commitments import change
from evaluation.reliability88.replay import START, measure, terms, usd
from evaluation.reliability88.verify import digest
from evaluation.intermittent89.compare import summary
from .panel import cases

HERE = Path(__file__).parent


def plans_for(r):
    policy = terms(r["limit"], 3)
    for day, amount in r["plans"]:
        assert type(day) is int and 9 <= day <= 30 and type(amount) is int and amount > 0
        payload = dict(day=str(START + timedelta(days=day - 1)), amount=usd(amount),
                       type="Commitment" if r["family"] == "reserved" else "Workload",
                       label=r["family"], confirm=True)
        policy = change(policy, payload, START, False)
    return policy["plans"]


def validate(r):
    assert len(r["truth"]) == 30 and type(r["limit"]) is int and r["limit"] > 0
    previous, last = [], 0
    for day, values in r["releases"]:
        assert last < day <= 38 and len(previous) <= len(values) <= min(day, 30)
        assert values != previous and all(type(v) is int and v >= 0 for v in values)
        previous, last = values, day
    assert previous == r["truth"]


def results(pairs):
    a, b = zip(*pairs)
    before, after = summary(a), summary(b)
    return dict(histories=len(pairs), usage=before, planned=after,
                gained=sum(x["after"] != "advance" and y["after"] == "advance" for x, y in pairs),
                lost=sum(x["after"] == "advance" and y["after"] != "advance" for x, y in pairs),
                target=after["advance"] * 5 > after["overruns"] * 4 and after["repeats"] <= before["repeats"])


def run(*, faster=False):
    if not __debug__:
        raise SystemExit("Enable assertions.")
    assert sha256((HERE / "panel.py").read_bytes()).hexdigest() == (
        "1ffe8d1c0d121d41c5aeef39c0b173490c30b9097542ba678c0b738b351c3f6e")
    panel = list(cases())
    assert len({r["id"] for r in panel}) == len(panel) == len({tuple(r["truth"]) for r in panel}) == 400
    pairs = []
    for r in panel:
        validate(r)
        if faster:
            lag = r["releases"][0][0] - 1
            assert 0 <= lag <= 3
            r = dict(r, releases=[(day - lag, values) for day, values in r["releases"]])
            validate(r)
        r = dict(r, mode="scheduled")
        baseline = measure(r, 3)
        planned = measure(r, 3, plans=plans_for(r))
        for field in ("original", "final", "corrections", "stale"):
            assert baseline[field] == planned[field]
        pairs.append((baseline, planned))
    return dict(all=results(pairs),
                revised=results([p for p in pairs if p[0]["corrections"]]),
                unchanged=results([p for p in pairs if not p[0]["corrections"]]),
                inputs=digest(panel), outcomes=digest(pairs)), pairs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path)
    parser.add_argument("--faster", action="store_true")
    args = parser.parse_args()
    scores, pairs = run(faster=args.faster)
    if args.audit:
        with args.audit.open("x") as out:
            json.dump(pairs, out)
    print(json.dumps(scores, indent=2))
    if scores != json.loads((HERE / ("faster.json" if args.faster else "expected.json")).read_text()):
        raise SystemExit("Inspect changed paired results.")
