"""Read-only independent source controls and saved XLSX checks. No product imports."""
import csv
import json
import sys
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
KEY = json.loads((HERE / "controls.json").read_text(), parse_float=Decimal)
ASTER = HERE.parents[1] / "examples" / "enterprise-v1"
FILES = ("previous.csv", "current.xlsx", "next.csv")
DAY = timedelta(days=1)


def source(file):
    if file.suffix == ".csv":
        with file.open(newline="", encoding="utf8") as stream:
            return list(csv.reader(stream))
    with ZipFile(file) as archive:
        sheet = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    records = []
    for i, row in enumerate(sheet.findall(".//{*}row"), 1):
        values = {c.get("r"): "".join(c.itertext()) for c in row}
        records.append([values.get(f"{column}{i}", "") for column in "ABCD"])
    return records


def aster(folder):
    expected = KEY["aster"]
    buckets = []
    for i, name in enumerate(FILES):
        assert (folder / name).read_bytes() == (ASTER / name).read_bytes()
        header, *rows, total = source(folder / name)
        assert header == ["date", "provider", "amount", "currency"]
        assert len(rows) == 84
        groups = Counter()
        start = date.fromisoformat(expected["starts"][i])
        assert start + 27 * DAY == date.fromisoformat(expected["ends"][i])
        for j, (when, provider, amount, currency) in enumerate(rows):
            day = date.fromisoformat(when)
            assert day == start + j // 3 * DAY
            assert provider == ("South", "North", "Harbor")[j % 3] and currency == "USD"
            groups[provider, day.weekday()] += Decimal(amount)
        for provider in ("South", "North", "Harbor"):
            assert sum(groups[provider, n] for n in range(7)) == expected[provider][i]
        assert sum(groups.values()) == expected["totals"][i]
        assert total == ["", "Total", f"{expected['totals'][i]}.00", "USD"]
        buckets.append(groups)
    delta = {k: buckets[1][k] - value for k, value in buckets[0].items()}
    assert max(delta, key=delta.get) == ("South", 1)
    assert delta["South", 1] == 43000
    assert sum(delta.values()) == 64000
    return buckets


def cedar(folder, today):
    expected = KEY["cedar"]
    histories = {}
    for stage in ("close", "delayed", "current", "duplicate", "corrected"):
        header, *rows = source(folder / f"cedar-{stage}.csv")
        if folder != HERE:
            number = ("close", "delayed", "current", "duplicate", "corrected").index(stage) + 1
            assert source(folder / "blind" / f"cedar-{number}.csv") == [header, *rows]
        assert header == ["date", "scope", "unit", "amount"]
        spec = expected[stage]
        assert len(rows) == spec["days"]
        dates = [date.fromisoformat(r[0]) for r in rows]
        assert all(r[1:3] == [expected["scope"], "USD"] for r in rows)
        if stage == "duplicate":
            assert rows[:-1] == histories["current"] and rows[-1] == rows[7]
            assert len(set(dates)) == len(rows) - 1 and spec["state"] == "Hold"
            continue
        histories[stage] = rows
        assert dates[0] == today - (44 if stage == "close" else 14) * DAY
        assert dates == [dates[0] + n * DAY for n in range(len(rows))]
        values = [Decimal(r[3]) for r in rows]
        actual = sum(values)
        assert actual == spec["actual"]
        assert expected["budget"] - actual == spec["remaining"]
        if stage == "close":
            assert actual / expected["budget"] == expected["threshold"]
        elif stage == "delayed":
            assert (today - dates[-1]).days - 1 == spec["missing"]
        else:
            for sample, metric in ((values, "paceClose"), (values[-7:], "recentClose")):
                close = actual + (30 - len(values)) * sum(sample) / len(sample)
                assert close.quantize(Decimal(".01"), rounding=ROUND_HALF_UP) == spec[metric]
    changes = [(i, a[3], b[3]) for i, (a, b) in enumerate(
        zip(histories["current"], histories["corrected"]), 1) if a != b]
    assert changes == [(8, "8000", "7000")]


def saved(file, groups):
    with ZipFile(file) as archive:
        assert archive.testzip() is None
        xml = lambda name: ET.fromstring(archive.read(f"xl/{name}.xml"))
        book = xml("workbook")
        assert book.find(".//{*}workbookView").get("activeTab") == "0"
        styles = xml("styles")
        fonts = styles.find("{*}fonts")
        formats = styles.find("{*}cellXfs")
        sheets = {}
        order = ("sheetPr sheetViews sheetFormatPr cols sheetData conditionalFormatting "
                 "dataValidations hyperlinks printOptions pageMargins pageSetup drawing tableParts").split()
        for i, tab in enumerate(book.findall(".//{*}sheet"), 1):
            sheet = xml(f"worksheets/sheet{i}")
            tags = [e.tag.split("}")[-1] for e in sheet]
            assert tags == sorted(tags, key=order.index)
            assert max(tags.count(tag) for tag in order if tag != "conditionalFormatting") <= 1
            assert sheet.find(".//{*}col").get("width") == "2"
            panes = sheet.findall(".//{*}pane")
            assert len(panes) == int(i in (2, 3, 4, 5, 6))
            if panes:
                assert panes[0].get("xSplit") == "2" and panes[0].get("ySplit") == str({2: 13, 4: 6}.get(i, 7))
            if i != 7:
                assert "conditionalFormatting" in tags
            if i == 4:
                assert "dataValidations" in tags and "tableParts" in tags
            cells = {node.get("r"): node for node in sheet.findall(".//{*}c")}
            sheets[tab.get("name")] = cells
            for ref, cell in cells.items():
                assert cell.get("t") != "e", (i, ref)
                formula = cell.findtext("{*}f")
                if formula:
                    assert "ISNUMBER(" not in formula and "#REF!" not in formula
                if cell.find("{*}v") is None and not formula:
                    continue
                font = fonts[int(formats[int(cell.get("s", "0"))].get("fontId", "0"))]
                assert font.find("{*}name").get("val") == "Helvetica Neue"
                assert font.find("{*}sz").get("val") == ("14" if ref == "B2" else "10"), (i, ref)
        assert list(sheets) == ["Summary", "Forecast", "Providers", "Decisions", "Cedar", "Aster", "START.HERE"]
        if file.name == "benchmark.xlsx":
            for column, period in zip("CDE", groups):
                for n in range(21):
                    cell = sheets["Providers"][f"{column}{35+n}"]
                    assert cell.findtext("{*}f")
                    assert Decimal(cell.findtext("{*}v")) == period[("South", "North", "Harbor")[n % 3], (n // 3 - 1) % 7]
            for ref, value in {"F12": 64000, "F14": 43000, "G12": -21000,
                               "G22": 86500, "G25": KEY["cedar"]["corrected"]["recentClose"]}.items():
                cell = sheets["Summary"][ref]
                assert cell.findtext("{*}f") and Decimal(cell.findtext("{*}v")) == value
        else:
            for name, ref in [("Aster", "D96"), ("Cedar", "E74"), ("Decisions", "F7")]:
                assert sheets[name][ref].find("{*}v") is None


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for this check.")
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    groups = aster(out / "packet" if out else ASTER)
    cedar(out / "packet" if out else HERE, date.fromisoformat(
        sys.argv[2] if len(sys.argv) > 2 else KEY["cedar"]["asOf"]))
    if out:
        for tag in ("benchmark", "participant"):
            saved(out / f"{tag}.xlsx", groups)
    print("Independent Decimal controls passed" + (" and both XLSX files verified" if out else ""))
