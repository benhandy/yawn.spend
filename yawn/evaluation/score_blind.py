"""Reproduce the sealed synthetic evaluation using the isolated enterprise parser."""
import argparse
import base64
from collections import Counter
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

from enterprise import duplicates, parser, preflight
from pilot import finance
from pilot.report import render_brief

ROOT = Path(__file__).resolve().parent


def load(split, study="blind"):
    if study == "provider_study":
        from .provider_study.panel import cases
    elif study == "blind":
        from .blind.panel import annotations, cases
    else:
        raise ValueError("Unknown study")
    items = list(cases(split))
    serial = [dict(c, files=[(ext, raw.hex()) for ext, raw in c["files"]]) for c in items]
    seal = hashlib.sha256(json.dumps(serial, sort_keys=True).encode()).hexdigest()
    if not items or seal != json.loads((ROOT / study / "seals.json").read_text())[split]:
        raise ValueError(f"{split} seal mismatch: {seal}")
    if len({c["id"] for c in items}) != len(items):
        raise ValueError("Duplicate case identifier")
    if study == "provider_study":
        return items, seal
    metadata = annotations(split)
    stamp = hashlib.sha256(json.dumps(metadata, sort_keys=True).encode()).hexdigest()
    if stamp != json.loads((ROOT / "blind/annotation_seals.json").read_text())[split]:
        raise ValueError("Annotation seal mismatch")
    return [dict(case, **metadata[case["id"]]) for case in items], seal


def verify(data, review):
    # Reconstruct the provider table from every evidence row. Preserve absence.
    totals = []
    for period in data:
        by_name = Counter()
        for number, row in enumerate(period["rows"], 2):
            if row["number"] != number:
                return "row coordinate"
            by_name[row["provider"]] += Decimal(row["amount"])
        if sum(by_name.values()) != Decimal(period["total"]):
            return "row sum"
        totals.append(by_name)
    drivers = review["drivers"]
    names = set().union(*totals)
    if len(drivers) != len(names) or {d["provider"] for d in drivers} != names:
        return "provider coverage"
    revisions = [SimpleNamespace(data=p, version=1) for p in data]
    brief = render_brief(revisions, review)
    for number, driver in enumerate(drivers, 1):
        name = driver["provider"]
        section = brief.split(f"\nProvider {number}   ")[1].split("\nProvider ")[0].splitlines()
        for i, period in enumerate(data):
            actual = driver["after" if i == len(data)-1 else "before"]
            if name not in totals[i]:
                if actual != "Absent":
                    return "missing provider treated as present"
                continue
            if Decimal(actual) != totals[i][name]:
                return "provider amount"
            rows = [str(r["number"]) for r in period["rows"] if r["provider"] == name]
            if f"   Export {i+1} · source rows {', '.join(rows)}" not in section:
                return "brief citations"
        if len(data) == 2 and Decimal(driver["change"]) != totals[1][name] - totals[0][name]:
            return "provider change"
    if "payment status are unknown" not in brief or "cannot establish cause or realized savings" not in brief:
        return "brief limitation"
    return None


def evaluate(case):
    data = []
    for ext, raw in case["files"]:
        try:
            data.append(parser.parse(raw, ext))
        except finance.Hold as exc:
            return dict(actual="hold", stage="first" if not data else "second", message=str(exc),
                        repeat=isinstance(exc, duplicates.Repeated))
    try:
        review = finance.review(*data)
    except finance.Hold as exc:
        return dict(actual="hold", stage="comparison", message=str(exc))
    ordered = sorted(data, key=lambda p: p["start"])
    with localcontext() as ctx:
        ctx.prec = 80
        error = verify(ordered, review)
    return dict(actual="accept", stage="review", totals=[p["total"] for p in data],
                currency=data[0]["currency"], checked=[p["checked"] for p in data],
                change=review["change"], leader=review["drivers"][0]["provider"], error=error)


def score(case, result):
    if result["actual"] != case["expected"]:
        return "false acceptance" if result["actual"] == "accept" else "unexpected hold"
    if result["actual"] == "hold":
        if case.get("repeat") and not result.get("repeat"):
            return "repeat not identified"
        if result["stage"] != case["hold_stage"]:
            return "wrong hold stage"
        if any(term in result["message"].lower() for term in ("timed out", "processing limit exceeded")):
            return "timeout"
        return "pass"
    if result["error"]:
        return result["error"]
    if list(map(Decimal, result["totals"])) != list(map(Decimal, case["totals"])):
        return "total"
    for key in ("currency", "leader", "checked"):
        if key in case and result[key] != case[key]:
            return key
    if len(case["files"]) == 2 and Decimal(case["change"]) != Decimal(result["change"]):
        return "net movement"
    return "pass"


def advice(case, signals):
    if len(signals) != 1:
        return "individual files only"
    if signals[0] == "preview":
        return "deferred" if case["files"][0][0] == "xlsx" else "CSV deferred"
    if case["expected"] == "accept":
        return "checked" if signals[0] == "checked" else "unnecessary warning"
    return "missed warning" if signals[0] == "checked" else "warned"


def run(split, study="blind"):
    items, seal = load(split, study)
    # Only the source bytes and extension cross the browser boundary.
    payload = [dict(ext=ext, body=base64.b64encode(raw).decode())
               for c in items for ext, raw in c["files"]]
    browser = subprocess.run(["node", str(ROOT / "blind_browser.cjs")], check=True,
                             input=json.dumps(dict(files=payload, rules=preflight.RULES)), text=True, stdout=subprocess.PIPE)
    signals = iter(json.loads(browser.stdout))
    rows = []
    for case in items:
        result = evaluate(case)
        observed = [next(signals) for _ in case["files"]]
        rows.append(dict(id=case["id"], family=case["family"], expected=case["expected"],
                         reason=case["reason"], formats=[ext for ext, _ in case["files"]],
                         scope_unconfirmed=case.get("scope_unconfirmed", False),
                         signals=observed, advice=advice(case, observed),
                         verdict=score(case, result), **result))
    if next(signals, None) is not None:
        raise ValueError("Unexpected browser result")
    return dict(study=study, split=split, synthetic=True, seal=seal, results=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("split", choices=["discovery", "holdout"])
    cli.add_argument("--study", choices=["blind", "provider_study"], default="blind")
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    report = run(args.split, args.study)
    if args.out:
        args.out.write_text(json.dumps(report, indent=2))
    failures = [row for row in report["results"] if row["verdict"] != "pass"
                or row["advice"] in ("unnecessary warning", "missed warning", "CSV deferred")]
    for row in failures:
        print(row["id"], row["verdict"], row["advice"], row.get("message", ""))
    print(args.split, len(report["results"]), "cases,", len(failures), "failures")
    raise SystemExit(int(bool(failures)))
