"""Aster Studio’s two additional, fixed-scope comparisons. Build time only."""
from datetime import date, timedelta
from decimal import Decimal
from html import escape
from pathlib import Path
from types import SimpleNamespace

from pilot import finance
from pilot.report import render_brief

ROOT = Path(__file__).resolve().parents[1] / "examples/enterprise-v1"
BILLS = (
    ("previous.csv", date(2026, 2, 1), "248000.00"),
    ("current.xlsx", date(2026, 3, 1), "312000.00"),
    ("next.csv", date(2026, 3, 29), "291000.00"),
)


def _load(filename, start, total):
    bill = finance.parse((ROOT / filename).read_bytes(), filename.split(".")[1])
    if (bill["currency"] != "USD" or not bill["checked"] or bill["control"] != 86
            or bill["total"] != total or len(bill["rows"]) != 84):
        raise ValueError("Check Aster Studio’s 84 charges and printed control.")
    # Row-to-row links require the same provider and day offset, not just equal totals.
    for i, row in enumerate(bill["rows"]):
        day, provider = divmod(i, 3)
        if (row["number"] != i + 2 or row["provider"] != ("South", "North", "Harbor")[provider]
                or row["date"] != (start + timedelta(days=day)).isoformat()):
            raise ValueError("Aster Studio’s matched source coordinates changed.")
    return bill


def _brief(before, after, result):
    revisions = [SimpleNamespace(data=bill, version=1) for bill in (before, after)]
    text = render_brief(revisions, result).replace(
        "Scope confirmed by the uploader.", "Same accounts and providers in both fictional exports.")
    match = result["match"]
    return ("Aster Studio · Fictional review\n" + text +
            f"\nProvider 1 · Row {match['rows'][0]['number']} in both exports\n"
            + result["next_step"].replace(match["provider"], "Provider 1") + "\n")
