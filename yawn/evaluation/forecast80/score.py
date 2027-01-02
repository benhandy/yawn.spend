"""Precommitted paired analysis. All routing and exposure arithmetic uses exact values."""
import json
import random
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
from statistics import median

from evaluation.challenger80 import NAMES
from generate import HOURS
from replay import DAY, LEVELS, SIMPLE, replay

INF = 10**8


def ratio(a, b):
    return round(float(a/b), 6) if b else None


def quantiles(values):
    if not values:
        return None
    ordered = sorted(values)
    return [ordered[(len(ordered)-1)//10], float(median(ordered))]


def signal(x, k):
    return x["first"].get(k, INF)


def slack(x, k, hours=None):
    c = x["c"]
    return x["stop"] - signal(x, k) - c["delivery"] - 60*(c["hours"] if hours is None else hours)


def metrics(items, k, hours=None):
    counts = Counter(dict(useful=0, false=0, late=0, missed=0, useful_cents=0, late_cents=0,
                          missed_cents=0, missed_flexible=0, flexible=0, repeats=0, false_repeats=0))
    lead, net, useful_net = [], [], []
    for x in items:
        c, t = x["c"], x["truth"]
        ahead = x["stop"] - signal(x, k)
        repeats = max(0, x["repeats"][k]-1)
        counts["repeats"] += repeats
        counts["days"] += x["checks"]["days"]
        counts["action_days"] += x["daily"][k]
        if not t["crossing"]:
            counts["false"] += ahead > 0
            counts["false_repeats"] += repeats
            counts["false_days"] += x["daily"][k]
            counts["negative_days"] += x["checks"]["days"]
            continue
        excess = t["total"] - c["budget"]
        margin = slack(x, k, hours)
        bucket = "useful" if margin > 0 else "late" if ahead > 0 else "missed"
        counts[bucket] += 1
        counts[bucket+"_cents"] += excess
        if ahead > 0:
            lead.append(ahead)
            net.append(margin)
        if margin > 0:
            useful_net.append(margin)
        # Only discretionary metered demand can be stopped. Never count a fixed
        # charge. Exposure cap applies independently to each fictional contract.
        counts["flexible"] += min(excess, sum(t["flexible"]))
        reachable = sum(v for v, minute in zip(t["flexible"], c["occurrence"])
                        if minute > x["stop"] - margin)
        counts["missed_flexible"] += min(excess, sum(t["flexible"])) - min(excess, reachable)
    positives = sum(counts[b] for b in ("useful", "late", "missed"))
    return dict(counts, cycles=len(items), breaches=positives, recall=ratio(counts["useful"], positives),
                fpr=ratio(counts["false"], len(items)-positives),
                daily_precision=ratio(counts["action_days"]-counts["false_days"], counts["action_days"]),
                daily_fpr=ratio(counts["false_days"], counts["negative_days"]),
                raw_minutes=quantiles(lead), net_minutes=quantiles(net), useful_minutes=quantiles(useful_net))


def accuracy(items, k):
    groups = defaultdict(list)
    steps, widths, covered = [], [], 0
    for x in items:
        c, total = x["c"], x["truth"]["total"]
        previous = {}
        for day, estimates, lo, hi in x["forecasts"]:
            v = estimates[k]
            if v is None:
                continue
            sample = (v-total, total, c["budget"])
            groups["available"].append(sample)
            if all(z is not None for z in estimates.values()):
                groups["common"].append(sample)
            groups["early" if day < 8 else "final" if c["size"]-day <= 7 else "middle"].append(sample)
            groups[c["family"]].append(sample)
            if day in (3, 5, 7, 10, 14):
                groups[f"day{day}"].append(sample)
            if day == (c["size"]+1)//2:
                groups["half"].append(sample)
            if day == c["size"]-7:
                groups["last_week"].append(sample)
            if day-1 in previous:
                steps.append(abs(v-previous[day-1]))
            previous[day] = v
            if k == "production":
                widths.append(hi-lo)
                covered += lo <= total <= hi
    rows = {}
    for group, samples in groups.items():
        errors, actuals, budgets = zip(*samples)
        absolute = list(map(abs, errors))
        n = len(errors)
        residuals = sorted(errors)
        rows[group] = dict(n=n, residual_p10_p90=[float(residuals[(n-1)*i//10]) for i in (1, 9)], mae=ratio(sum(absolute), n), median=float(median(absolute)),
                           wape=ratio(sum(absolute), sum(actuals)),
                           budget_mae=ratio(sum(e/b for e, b in zip(absolute, budgets)), n),
                           bias=ratio(sum(errors), n), over=ratio(sum(e > 0 for e in errors), n),
                           under=ratio(sum(e < 0 for e in errors), n))
    days = sum(x["checks"]["days"] for x in items)
    available = len(groups["available"])
    return dict(groups=rows, days=days, abstentions=days-available, availability=ratio(available, days),
                adjacent_change=ratio(sum(steps), len(steps)), scenario_coverage=ratio(covered, len(widths)),
                scenario_width=ratio(sum(widths), len(widths)))


def paired(items, a, b, bootstrap=False):
    counts = Counter()
    differences = []
    clusters = defaultdict(Counter)
    for x in items:
        cluster = clusters[x["c"]["business"]]
        first, second = (signal(x, k) for k in (a, b))
        if not x["truth"]["crossing"]:
            change = int(first < x["stop"])-int(second < x["stop"])
            counts["extra_false"] += change > 0
            counts["avoided_false"] += change < 0
            cluster["false"] += change
            continue
        excess = x["truth"]["total"]-x["c"]["budget"]
        earlier = "earlier" if first < second else "later" if first > second else "tie"
        if min(first, second) < x["stop"]:
            counts[earlier+"_cents"] += excess
        one, two = (slack(x, k) > 0 for k in (a, b))
        outcome = ("both" if two else "won") if one else ("lost" if two else "neither")
        if one and two:
            differences.append(second-first)
        counts[outcome] += 1
        counts[outcome+"_cents"] += excess
        cluster["net"] += int(one)-int(two)
        cluster["reference"] += two
        cluster["cents"] += (int(one)-int(two))*excess
    gain = counts["won"]-counts["lost"]
    result = dict(counts, useful_delta=gain, relative=ratio(gain, counts["lost"]+counts["both"]),
                  mutual_useful_gain_minutes=quantiles(differences))
    if bootstrap:
        rng = random.Random(39002)
        draws = defaultdict(list)
        ids = sorted(clusters)
        for _ in range(2000):
            sample = [clusters[rng.choice(ids)] for _ in ids]
            totals = {key: sum(s[key] for s in sample) for key in ("net", "false", "reference", "cents")}
            for key in ("net", "false", "cents"):
                draws[key].append(totals[key])
            if totals["reference"]:
                draws["relative"].append(ratio(totals["net"], totals["reference"]))
        result["cluster_95"] = {k: [sorted(v)[49], sorted(v)[1949]] for k, v in draws.items()}
    return result


def ranking(summary, key):
    result = summary[key]
    return result["false"]-result["useful"], result["false"], key


def short(m):
    return {k: m[k] for k in ("cycles", "breaches", "useful", "late", "missed", "false",
                              "useful_cents", "missed_cents", "missed_flexible", "recall")}


def analyze(split, names):
    ledgers, truth = [map(json.loads, Path(split+suffix+".jsonl").read_text().splitlines())
                      for suffix in ("", ".truth")]
    items = [replay((c, t, names)) for c, t in zip(ledgers, truth, strict=True)]
    checks = Counter()
    checks['businesses'] = len(set(x['c']['business'] for x in items))
    groups = defaultdict(list)
    base = (*SIMPLE, *names, "production", "historical")
    for i, x in enumerate(items):
        c = x["c"]
        checks.update(x["checks"])
        for field in ("family", "hours", "feed", "terms", "threshold", "hard"):
            groups[field+"/"+str(c[field])].append(x)
        if x["truth"]["total"]*10 >= c["budget"]*11:
            groups["material"].append(x)
            if x["checks"]["pressure"] >= 3:
                groups["observable"].append(x)
        if c["family"] == "surprise" and i % 2:
            other = items[i-1]
            assert c["ledger"][:-1] == other["c"]["ledger"][:-1]
            for k in base:
                assert signal(x, k) == signal(other, k)
            assert x["forecasts"] == other["forecasts"]
            checks["twins"] += 1
    extra = ["unrestricted", "week", "half", *("minimum"+str(d) for d in (1, 2, 3, 5, 7, 10, 14)),
             *(prefix+str(k) for prefix in ("native", "fast") for k in (*LEVELS, "configured")),
             *("prompt/"+k for k in ("pace", *names)), *("only/"+k for k in (*SIMPLE, *names)),
             *(prefix+"/"+k for prefix in ("office", "mwf", "raw") for k in base)]
    summary = {k: metrics(items, k) for k in (*base, *extra)}
    if split == "validation":
        winner, control = min(names, key=lambda k: ranking(summary, k)), min(SIMPLE, key=lambda k: ranking(summary, k))
    else:
        winner, control = names[0], json.loads(Path("validation.json").read_text())["control"]
    scenarios = {"native": ["fastconfigured"], "daily": [control],
                 "finance": ["office/"+control, "fastconfigured"],
                 "portfolio": ["fastconfigured", control, "office/historical", "last7"]}
    for key, members in scenarios.items():
        for x in items:
            t = min(signal(x, k) for k in members)
            x["first"]["stack/"+key] = t
            x["first"]["plus/"+key] = min(t, signal(x, winner))
        for prefix in ("stack/", "plus/"):
            summary[prefix+key] = metrics(items, prefix+key)
    main = sorted(set((winner, control, "production", "pace", "unrestricted", "historical",
                       "nativeconfigured", "fastconfigured", "prompt/"+winner)))
    cases = {x["c"]["id"]: {k: signal(x, k) for k in main if signal(x, k) < x["stop"]}
             for x in items if x["truth"]["crossing"] and
             (slack(x, winner) > 0) != (slack(x, control) > 0)}
    return dict(discordant=cases, winner=winner, control=control, checks=checks, summary=summary,
                accuracy={k: accuracy(items, k) for k in base},
                paired={k: paired(items, winner, k, k in {control, "production", "pace", "unrestricted"})
                        for k in summary if k != winner},
                incremental={k: paired(items, "plus/"+k, "stack/"+k) for k in scenarios},
                groups={g: {k: short(metrics(xs, k)) for k in main} for g, xs in groups.items()},
                hours={str(h): {k: short(metrics(items, k, h)) for k in main} for h in HOURS})


if __name__ == "__main__":
    split = sys.argv[1]
    assert split in ("validation", "holdout") and 1 <= len(NAMES) <= 3
    assert len(set(NAMES)) == len(NAMES)
    names = tuple(NAMES) if split == "validation" else (json.loads(Path("validation.json").read_text())["winner"],)
    assert set(names) <= set(NAMES)
    print(json.dumps(analyze(split, names), sort_keys=True, indent=2))
