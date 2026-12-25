"""Separate whole-calendar-month comparison. No resampling of daily evidence."""
from datetime import date, timedelta
from fractions import Fraction

from evidence.ingest import display, money


def signed(value):
    return ("+" if value > 0 else "") + display(value)


def adjacent(records, current):
    """Only immediately adjacent, checked months on identical reporting terms."""
    doc = current["doc"]
    key = str(date.fromisoformat(doc["start"]) - timedelta(days=1))
    prior = next((row for row in reversed(records) if row["doc"]["end"] == key), None)
    if not prior or not prior["usage"] or not current["usage"]:
        return
    left = prior["doc"]
    if (any(left[k] != doc[k] for k in ("rule", "issuer", "payer")) or
            prior["scope"] != current["scope"] or left["ref"] == doc["ref"]):
        return
    days = int(key[-2:]), int(doc["end"][-2:])
    a, b = money(prior["cost"]), money(current["cost"])
    # Keep the exact fraction even when no finite decimal exists.
    pace = Fraction(b, days[1]) - Fraction(a, days[0])
    return dict(start=left["start"], previous=prior["cost"], days=days,
                change=signed(b-a), pretax=signed(money(doc["before"])-money(left["before"])),
                direction="higher" if pace > 0 else "lower" if pace < 0 else "unchanged",
                prior_ref=left["ref"], usage=prior["usage"])
