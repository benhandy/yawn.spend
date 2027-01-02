"""Compare the saved packet with the application only after keys are frozen."""
from datetime import date, timedelta
from decimal import Decimal
import json
import os
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED

import django
from django.core.files.uploadedfile import SimpleUploadedFile

from .forms import FORMS, prepare


def check(folder, today):
    from enterprise.watch_input import snapshot
    from enterprise.watch_math import evaluate
    from pilot.finance import parse, review

    keys = json.loads((folder / "keys.json").read_text())
    assert keys == prepare(today)
    for name, key in keys.items():
        path = folder / name
        a = key["aster"]
        bills = []
        for i, file in enumerate(["previous.csv", "current.xlsx", "next.csv"]):
            bill = parse((path / file).read_bytes(), file.split(".")[1])
            assert bill["checked"] and Decimal(bill["total"]) == Decimal(a["totals"][i]["total"])
            bills.append(bill)
        for i, (old, new) in enumerate(zip(bills, bills[1:])):
            answer = review(new, old, include_match=True)
            assert Decimal(answer["change"]) == Decimal(a["changes"][i]["total"])
            assert answer["drivers"][0]["provider"] == a["lead"]
            for row in answer["drivers"]:
                assert Decimal(row["change"]) == Decimal(a["changes"][i][row["provider"]])
            if i == 0:
                # Confirm the largest matched increase using all source charges.
                before, after = answer["match"]["rows"]
                assert before["number"] == after["number"] == a["peakRow"]
                assert before["provider"] == after["provider"] == a["lead"]
                assert Decimal(after["amount"]) - Decimal(before["amount"]) == Decimal(answer["match"]["change"])
                diffs = [Decimal(y["amount"]) - Decimal(x["amount"])
                         for x, y in zip(old["rows"], new["rows"]) if x["provider"] == a["lead"]]
                assert Decimal(answer["match"]["change"]) == max(diffs)
        c = key["cedar"]
        for n, target in enumerate(c["files"], 1):
            start = today - timedelta(days=44 if n == 1 else 14)
            policy = dict(start=str(start), end=str(start + timedelta(days=29)), limit="180000",
                          kind="USD", scope="Cedar / compute", threshold=90, freshness=0)
            file = path / f"cedar-{n}.csv"
            upload = SimpleUploadedFile(file.name, file.read_bytes())
            try:
                rows = snapshot(upload, policy)
            except ValueError as e:
                assert target["state"] == "Hold" and "repeated day" in str(e)
                continue
            assert target["state"] != "Hold"
            result = evaluate(policy, rows, today)
            assert result["status"] == {1: "closed", 2: "stale", 3: "projected", 5: "projected"}[n]
            for src, dest in [("used", "actual"), ("remaining", "remaining"),
                              ("projected", "recentClose"), ("cycle_projection", "paceClose")]:
                if dest not in target:
                    assert not result[src]
                    continue
                assert Decimal(result[src].replace("$", "").replace(",", "")) == Decimal(target[dest])
            if n == 3:
                previous = dict(rows)
            if n == 5:
                assert [(d, int(previous[d]), int(v)) for d, v in rows if previous[d] != v] == [
                    (c["revised"], c["before"], c["after"])]
        print(name, "both comparisons, peak row", a["peakRow"], "and Cedar files passed")


def package(folder):
    # Only named outputs. No research records, calculations or future solution
    # files are copied into the participant archive.
    files = ["previous.csv", "current.xlsx", "next.csv"] + [f"cedar-{i}.csv" for i in range(1, 6)]
    for tag, names in [
        ("participant", ["participant.xlsx"] + [f"{k}/{f}" for k in FORMS for f in files]),
        ("facilitator", ["keys.json"] + [f"native/{k}/{f[:-4]}.txt" for k in FORMS for f in files[3:]]
         + [f".proof/{k}-{tab}.png" for k in FORMS for tab in ("Summary", "Forecast")]),
    ]:
        with ZipFile(folder / (tag+".zip"), "x", ZIP_DEFLATED) as archive:
            for name in names:
                archive.write(folder / name, name.removeprefix(".proof/"))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    os.environ["DJANGO_SETTINGS_MODULE"] = "enterprise.settings"
    django.setup()
    target = Path(sys.argv[1])
    check(target, date.fromisoformat(sys.argv[2]))
    package(target)
