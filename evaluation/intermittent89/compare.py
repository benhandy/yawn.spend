"""Compare actual notice dates, paired by business history, without refitting."""
from collections import Counter

from enterprise.watch_priority import transition
from evaluation.reliability88.replay import measure
from evaluation.reliability88.verify import digest
from . import baseline

FIRST = "f3b52cee8f3d01fa806a814d745837c79b54395d672c8d139485b9c330c5ed6d"
MODES = ("outages", "outages_corrected")


def cutoffs(record):
    releases = dict(record["releases"])
    count = 0
    for day in range(1, 39):
        if day in releases:
            count = len(releases[day])
        yield count



def validate(panel):
    assert len(panel) == 800
    base = {r["id"]: r for r in panel if r["mode"] == "outages"}
    assert len(base) == len({tuple(r["truth"]) for r in base.values()}) == 400
    assert {(r["id"], r["mode"]) for r in panel} == {(key, m) for key in base for m in MODES}
    for r in panel:
        partner = base[r["id"]]
        assert all(r[k] == partner[k] for k in ("truth", "limit", "family"))
        assert len(r["truth"]) == 30 and type(r["limit"]) is int and r["limit"] > 0
        previous, last = [], 0
        for day, values in r["releases"]:
            assert last < day <= 38 and len(previous) <= len(values) <= min(day, 30)
            assert values != previous and all(type(v) is int and v >= 0 for v in values)
            if r["mode"] == "outages":
                assert values == r["truth"][:len(values)]
            previous, last = values, day
        assert previous == r["truth"]
        visible = list(cutoffs(r))
        assert visible == list(cutoffs(partner))
        assert any(visible[i] < i + 1 and visible[i+1] == i + 2 for i in range(29))


def summary(rows):
    totals = Counter({k: 0 for k in ("advance", "short", "same", "late", "absent", "investigate", "quiet")})
    for row in rows:
        totals[row["after"]] += 1
        totals["overruns"] += row["final"] is not None
        totals["strict"] += row["excluding_corrections"] == "advance"
        totals["repeats"] += max(0, len(row["projections"]) - 1)
        totals["all_notices"] += len(row["notices"])
        totals["corrections"] += len(row["corrections"])
    return dict(totals)


def run(confirmation=False):
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    from .panel import cases
    panel = list(cases())
    assert digest(panel) == FIRST
    if confirmation:
        fresh = list(cases(519909995))
        assert {tuple(r["truth"]) for r in fresh}.isdisjoint(tuple(r["truth"]) for r in panel)
        assert digest(fresh) == "4f0d123d578301b1a318c69f4e5ee131f48938b021a8af9acaec78df5f8b6ff7"
        panel = fresh
    validate(panel)
    results = {"inputs": digest(panel)}
    audit = []
    for mode in MODES:
        old, new = [], []
        for record in panel:
            if record["mode"] != mode:
                continue
            a = measure(record, 3, baseline.transition)
            b = measure(record, 3, transition)
            assert a["corrections"] == b["corrections"] and a["stale"] == b["stale"]
            old.append(a)
            new.append(b)
            audit.append(dict(baseline=a, candidate=b))
        prior, live = summary(old), summary(new)
        results[mode] = dict(baseline=prior, candidate=live,
                             gained=sum(a["after"] != "advance" and b["after"] == "advance"
                                        for a, b in zip(old, new)),
                             lost=sum(a["after"] == "advance" and b["after"] != "advance"
                                      for a, b in zip(old, new)),
                             target=live["advance"] * 5 > live["overruns"] * 4
                             and live["repeats"] < prior["repeats"])
    results["outcomes"] = digest(audit)
    return results, audit
