"""Non-blind development replay. Compare exact predictions on identical UTC prefixes."""
from datetime import date, timedelta
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from random import Random
from statistics import mean, median

from .test_watch_math import chronological_panel
from .watch_math import evaluate


ORIGINAL = "dfa49509fe073887259f645503bd0950594e517a541fdd3b891c494dd5d789d8"


def development():
    """USD daily totals. Stratify by mechanism. Do not sample limits from actual closes."""
    rng = Random(7511)
    start = date(2024, 2, 10)
    for i in range(20):
        base = rng.randrange(200, 8000)
        days = rng.choice([28, 29, 30, 31, 60])
        jump = rng.randrange(8, days - 4)
        limit = days * base * rng.randrange(75, 161) // 100
        policy = dict(start=str(start), end=str(start + timedelta(days=days-1)), kind="USD",
                      limit=str(limit), scope="Synthetic", threshold=85, freshness=0)
        series = {
            "steady": [base + rng.randrange(-base//8, base//8) for _ in range(days)],
            "noisy ramp": [base + t*base//days + rng.randrange(-base//20, base//20) for t in range(days)],
            "weekly": [base * (4 if t % 7 == 1 else 1) for t in range(days)],
            "batch": [base * (8 if t == jump else 1) for t in range(days)],
            "launch": [base * (2 if t >= jump else 1) for t in range(days)],
            "stop": [base if t < jump else 0 for t in range(days)],
            "decline": [base - t*base//(2*days) for t in range(days)],
            "variable": [rng.randrange(2*base) for _ in range(days)],
        }
        for label, path in series.items():
            for cutoff in range(4, days, 4):
                rows = [[str(start + timedelta(days=t)), str(v)] for t, v in enumerate(path[:cutoff])]
                yield label, path, cutoff, (policy, rows, start + timedelta(days=cutoff))


def replay(panel, verbose=False):
    samples, errors_by_group = {}, {}
    fingerprint = hashlib.sha256()
    for label, path, cutoff, inputs in panel:
        policy, _, _ = inputs
        limit = int(policy["limit"])
        used, closed = sum(path[:cutoff]), sum(path)
        fingerprint.update(json.dumps([label, path, cutoff, limit], separators=(",", ":")).encode())
        if used > limit:
            continue
        result = evaluate(*inputs)
        recent = path[max(0, cutoff-7):cutoff]
        estimates = {"recent": used + Fraction(sum(recent)*(len(path)-cutoff), len(recent)),
                     "cycle": Fraction(used*len(path), cutoff)}
        assert estimates["recent"] == Fraction(result["projected_exact"])
        if "outlook_exact" in result:
            estimates["adaptive"] = Fraction(result["outlook_exact"])
        for key, estimate in estimates.items():
            label_code = ("T" if (estimate > limit) == (closed > limit) else "F") + ("P" if estimate > limit else "N")
            lead = next((t-cutoff for t in range(cutoff, len(path)) if sum(path[:t+1]) > limit), None)
            sample = (estimate - closed, label_code, lead, max(0, closed-limit))
            samples.setdefault(key, []).append(sample)
            days = len(path)-cutoff
            for group in (label, "1-7" if days <= 7 else "8-14" if days <= 14 else "15+"):
                errors_by_group.setdefault(group, {}).setdefault(key, []).append(abs(estimate-closed))
            if verbose and label_code.startswith("F"):
                print(key, label, cutoff, label_code, round(estimate), closed-limit, lead)
        if "adaptive" in estimates:
            warned = result["status"] == "projected"
            assert warned == (max(estimates["adaptive"], estimates["recent"]) > limit)
            code = ("T" if warned == (closed > limit) else "F") + ("P" if warned else "N")
            samples.setdefault("either warning", []).append((None, code, lead, max(0, closed-limit)))
    print("panel sha256", fingerprint.hexdigest())
    for group, methods in errors_by_group.items():
        print(group, "n", len(methods["recent"]), "MAE", {k: round(mean(v)) for k, v in methods.items()})
    for key, group in samples.items():
        errors = [abs(e) for e, *_ in group if e is not None]
        hits = [lead for _, status, lead, _ in group if status == "TP"]
        if errors:
            print(key, "MAE", round(mean(errors)), "median", round(median(errors)),
                  "bias", round(mean(row[0] for row in group)))
        print(key, len(group), "lead", round(mean(hits), 1) if hits else None,
              {s: sum(status == s for _, status, *_ in group) for s in ("TP", "FN", "FP", "TN")},
              "missed USD (observation weighted)", sum(amt for _, s, _, amt in group if s == "FN"))


if __name__ == "__main__":
    assert hashlib.sha256(Path(__file__).with_name("test_watch_math.py").read_bytes()).hexdigest() == ORIGINAL
    replay(chronological_panel(), verbose=True)
    replay(development())
