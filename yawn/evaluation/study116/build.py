"""Build the offline, facilitator-owned kit from the original replay only."""
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sys
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile

from .design import INVOICES, invoice, keys
from . import pages


def check_blank(path, day):
    """Refuse a worked workbook or a stale cutoff, even when named participant."""
    with ZipFile(path) as archive:
        for sheet, first, end, cols in [(4, 7, 20, "BCDEFG"), (5, 41, 169, "BCDE"), (6, 96, 268, "BCDE")]:
            cells = ElementTree.fromstring(archive.read(f"xl/worksheets/sheet{sheet}.xml"))
            for cell in cells.findall(".//{*}c"):
                addr = cell.attrib["r"]
                if addr[0] not in cols or not first <= int(addr[1:]) <= end:
                    continue
                # Only source blocks. Cedar and Aster have intervening label rows.
                step, n = (33, 30) if sheet == 5 else (88, 85) if sheet == 6 else (14, 14)
                if (int(addr[1:])-first) % step < n and len(cell):
                    raise ValueError(f"Populated participant input at {sheet}/{addr}")
        forecast = ElementTree.fromstring(archive.read("xl/worksheets/sheet2.xml"))
        if int(forecast.findtext(".//{*}c[@r='C7']/{*}v")) != (day-date(1899, 12, 30)).days:
            raise ValueError("Regenerate the workbook for this UTC cutoff")


def compare(packet, day):
    import django
    from django.conf import settings
    from enterprise.profile import application_settings
    settings.configure(**application_settings(), DATABASE_ROUTERS=[])
    django.setup()
    from evaluation.workbook82.check import check
    from enterprise import invoice_math, native_cost, weekday
    from pilot import finance

    check_blank(packet / "participant.xlsx", day)
    check(packet, day)
    controls = keys(day)
    for form, key in controls.items():
        # Read the persisted, recalculated spreadsheet output independently.
        rows = json.loads((packet / ".proof" / f"{form}.txt").read_text(), parse_float=Decimal)["values"]
        a = key["aster"]
        for i, label in enumerate(("South", "North", "Harbor", "total", None, "matched"), 1):
            if label:
                assert rows[i][1:] == [Decimal(r[label]) for r in a["totals"]+a["changes"]]
        for pos, file in enumerate(key["cedar"]["files"], 1):
            assert rows[19][pos] == file["state"]
            for index, name in enumerate(("actual", "remaining", "paceClose", "recentClose"), 14):
                assert rows[index][pos] == (Decimal(file[name]) if name in file else "n.a.")
        periods = [finance.parse((packet / form / name).read_bytes(), name.split(".")[1])
                   for name in ("previous.csv", "current.xlsx", "next.csv")]
        for i, (older, newer) in enumerate(zip(periods, periods[1:])):
            result = finance.review(older, newer, include_match=True)
            groups = weekday.subtotals([older, newer], result)
            assert result["match"]["provider"] == a["lead"]
            group = next(g for g in groups if g["day"] == a["weekday"])
            assert Decimal(group["before"]) == Decimal(a["totals"][i]["matched"])
            assert Decimal(group["after"]) == Decimal(a["totals"][i+1]["matched"])
            assert Decimal(group["change"]) == Decimal(a["changes"][i]["matched"])
        bills = invoice(form)
        report = native_cost.project(bills["cost.csv"])
        summary = invoice_math.read(bills["invoice.json"])
        gap = invoice_math.compare(summary, report)
        assert Decimal(report["total"]) == 240000
        assert tuple(map(Decimal, [summary["before"], summary["tax"], summary["total"], gap])) == INVOICES[form]
    return controls


def envelopes(packet, form):
    """The participant never receives an index, neighbouring release or navigation."""
    base = packet / form
    for label, (title, prompt, files) in pages.CARDS.items():
        payload = invoice(form) if label == "invoice" else {f: (base / f).read_bytes() for f in files}
        payload["Read first.html"] = pages.card(title, prompt, payload).encode()
        yield label, payload


def build(packet, out, day):
    if not __debug__:
        raise RuntimeError("Rehearsal requires assertions")
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    controls = compare(packet, day)
    out.mkdir(parents=True)
    (out / "releases").mkdir()
    for form, key in controls.items():
        for label, payload in envelopes(packet, form):
            with ZipFile(out / f"releases/{form}-{label}.zip", "x", ZIP_DEFLATED) as archive:
                for name, data in payload.items():
                    archive.writestr(name, data)
        (out / f"key-{form}.html").write_text(pages.key(form, key))
    (out / "participant.xlsx").write_bytes((packet / "participant.xlsx").read_bytes())
    (out / "record.html").write_text(pages.record())
    (out / "index.html").write_text(pages.home(day))
    files = sorted(p for p in out.rglob("*") if p.is_file())
    (out / "checksums.txt").write_text("".join(
        f"{sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out)}\n" for p in files))
    print(f"Checked {len(controls)} matched forms, {len(controls)*len(pages.CARDS)} isolated releases. {out}")


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]), date.fromisoformat(sys.argv[3]))
