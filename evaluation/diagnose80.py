"""Diagnose the released discovery79 holdout. Never use unreleased panels here."""
import json
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

from evaluation.challenger80 import NAMES, predict
from evaluation.discovery79.generate import DAY, snapshots


def pair(action, pace):
    if action and pace:
        return "both"
    return "action_only" if action else "pace_only" if pace else "neither"


def stages(case, stop, first):
    """Ordered, mutually exclusive first losses under the released timing assumptions."""
    # First three charges must have occurred, been published and become available.
    public = max(case["publication"][:3])
    for key, minute in (
        ("occurrence", case["occurrence"][2]),
        ("publication", public),
        ("availability", public + 20),
        ("ingestion", first.get("three", stop)),
        ("validation", first.get("three", stop)),  # instantaneous in #79
        ("fresh_eligible", first.get("fresh", stop)),
        ("visible", first.get("visible", stop)),
        ("action", first.get("action", stop)),
    ):
        if minute >= stop:
            return key
    receipt = first["action"] + case["delivery"]
    for key, percent in (("delivery", 0), ("queue", 10), ("investigation", 40),
                         ("approval", 70), ("execution", 90), ("propagation", 100)):
        if receipt + case["hours"] * 60 * percent // 100 >= stop:
            return key
    return "useful"


def frozen(case, shown):
    """Rebuild an individual decision with the released engine."""
    from enterprise.watch_math import evaluate

    start = date.fromisoformat(case["start"])
    days = [str(start + timedelta(days=i)) for i in range(len(case["ledger"]))]

    def usd(cents):
        return f"{cents // 100}.{cents % 100:02}"

    policy = dict(start=days[0], end=days[-1], scope="test", kind="USD",
                  limit=usd(case["cap"]), threshold=case["threshold"], freshness=0,
                  paused=False, rate="", lead_days=(case["hours"] + 23) // 24)
    rows = [[day, usd(v)] for day, v in zip(days, shown)]
    result = evaluate(policy, rows, start + timedelta(days=len(shown)))
    return policy, result


def deferral(case, shown):
    from enterprise.watch_priority import _signal

    policy, result = frozen(case, shown)
    escalate, reason = _signal(policy, result)
    assert result["status"] == "projected" and not escalate
    return reason


def diagnose(root):
    cases = map(json.loads, (root / "holdout.jsonl").read_text().splitlines())
    records = json.loads((root / "holdout-candidate.raw").read_text())
    report = defaultdict(Counter)
    errors = Counter()
    denominator = 0
    for case, record in zip(cases, records, strict=True):
        assert case["id"] == record["id"]
        cap, stop, size = case["cap"], record["stop"], len(case["ledger"])
        positive = record["crossing"] is not None
        deadline = stop - (case["delivery"] + case["hours"] * 60 if positive else 0)
        first = record["first"].copy()
        pace_error = Fraction()
        seen = set()
        latest = None
        for now, shown in snapshots(case):
            if now >= stop or now in seen:
                continue
            seen.add(now)
            n, used = len(shown), sum(shown)
            if n >= 3:
                first.setdefault("three", now)
            if n != now // DAY:
                report["abstention"]["lag_or_absent"] += 1
                continue
            if n < 3:
                # The panel has no earlier fresh actual-threshold events.
                assert used * 100 < cap * case["threshold"]
                report["abstention"]["short_fresh"] += 1
                if used * size >= cap * n:
                    first.setdefault("immature_pace", now)
                continue
            first.setdefault("fresh", now)
            if used > cap:
                report["abstention"]["already_over"] += 1
            else:
                latest = shown
                denominator += 1
                pace_error += abs(Fraction(used * size, n) - record["total"])
            for name in (*NAMES, "recent3", "recent7"):
                if name in NAMES:
                    close, flag = predict(name, tuple(shown), size, cap, (case["hours"] + 23) // 24)
                else:
                    recent = shown[-int(name[-1]):]
                    close = used + Fraction(sum(recent) * (size - n), len(recent))
                    flag = close >= cap
                if used <= cap:
                    errors[name] += abs(close - record["total"])
                if flag or used * 100 >= cap * case["threshold"]:
                    first.setdefault(name, now)
            if used * size >= cap * n:
                first.setdefault("fresh_pace", now)
            if used * size >= cap * n or used * 100 >= cap * case["threshold"]:
                first.setdefault("matched", now)
            if now == first.get("visible") and first.get("action", stop) >= deadline > now:
                key = "deferred_positive" if positive else "deferred_negative"
                report[key][deferral(case, shown)] += 1

        def hit(key):
            return first.get(key, stop) < deadline

        action, pace = hit("action"), hit("equal_pace100")
        group = "useful" if positive else "false"
        errors["matched"] += pace_error
        errors["action"] += Fraction(record["absolute"])
        for name in (*NAMES, "recent3", "recent7"):
            report[group + "_signals"][name] += hit(name)
        report[group][pair(action, pace)] += 1
        report[group + "_matched"][pair(action, hit("matched"))] += 1
        report[group + "_action"][case["family"]] += action
        report[group + "_pace"][case["family"]] += pace
        for key in ("action", "visible", "equal_pace100", "fresh_pace", "matched"):
            report[group + "_signals"][key] += hit(key)
        if hit("matched") and not action:
            assert hit("visible")
        if pace and not action:
            cause = ("stale_only" if not hit("fresh_pace") else
                     "deferred" if hit("visible") else "no_projection_or_threshold")
            report[group + "_pace_only"][cause] += 1
        if action and not pace:
            cause = "actual_also" if hit("equal_configured") else "projection_only"
            report[group + "_action_only"][cause] += 1
        if hit("immature_pace") and not hit("fresh_pace"):
            report["incremental_days_1_2"][group] += 1
        if positive:
            stage = stages(case, stop, first)
            assert (stage == "useful") == action
            report["first_loss"][stage] += 1
            latest_signal = max(first.get(k, stop) for k in ("action", "equal_pace100"))
            if not action and not pace and latest_signal < stop:
                report["both_late"]["advance"] += 1
                if latest:
                    _, result = frozen(case, latest)
                    current = Fraction(result["outlook_exact"] or result["projected_exact"]) * 100
                    simple = Fraction(sum(latest) * size, len(latest))
                    total = record["total"]
                    if all(v > cap and abs(v - total) * 10 <= total for v in (simple, current)):
                        report["both_late"]["both_over_and_within_10pct_at_last_fresh_forecast"] += 1
        if latest is not None:
            delta = Fraction(record["absolute"]) - pace_error
            winner = "action" if delta < 0 else "pace" if delta > 0 else "tie"
            report[group + "_lower_error_" + winner][pair(action, pace)] += 1
    assert sum(report["abstention"].values()) == 17661
    assert denominator == 33582
    assert report["useful_signals"]["action"] == 461 and report["false_signals"]["action"] == 286
    assert report["useful_signals"]["equal_pace100"] == 533
    assert report["false_signals"]["equal_pace100"] == 251
    report["mae_usd_rounded"] = {k: round(v / (100 * denominator)) for k, v in errors.items()}
    return report


if __name__ == "__main__":
    scratch = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(scratch / "candidate"))
    print(json.dumps(diagnose(scratch), indent=2, sort_keys=True))
