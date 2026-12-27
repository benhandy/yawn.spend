"""Supporting arithmetic for an already accepted, matched four-week comparison."""
from datetime import date

from evidence.ingest import display, money

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def subtotals(periods, result):
    match = result.get("match")
    if not match or len(periods) != 2 or not all(p.get("checked") for p in periods):
        return []
    old, new = periods
    if (old["currency"] != new["currency"] or
            (date.fromisoformat(new["start"]) - date.fromisoformat(old["start"])).days != 28):
        return []
    groups = []
    for period in periods:
        start = date.fromisoformat(period["start"])
        if (date.fromisoformat(period["end"]) - start).days != 27:
            return []
        days = {}
        for row in period["rows"]:
            if row["provider"] == match["provider"]:
                day = date.fromisoformat(row["date"])
                if day in days or not 0 <= (day - start).days < 28:
                    return []
                days[day] = row
        if len(days) != 28:
            return []
        groups.append([[days[d] for d in sorted(days) if d.weekday() == n] for n in range(7)])
    evidence = []
    for name, earlier, later in zip(DAYS, *groups):
        before, after = [sum(money(r["amount"]) for r in rows) for rows in (earlier, later)]
        lines = [", ".join(str(r["number"]) for r in rows) for rows in (earlier, later)]
        change = ("+" if after > before else "") + display(after - before)
        evidence.append(dict(day=name, before=display(before), after=display(after),
                             change=change, earlier=lines[0], later=lines[1]))
    return evidence


def brief(rows, unit):
    if not rows:
        return ""
    parts = [f"Provider 1 · four of each weekday · {unit} · included in the totals above"]
    for r in rows:
        parts.append(f"{r['day']} · {r['before']} (rows {r['earlier']}) → "
                     f"{r['after']} (rows {r['later']}) · {r['change']}")
    return "\n" + "\n".join(parts) + "\n"
