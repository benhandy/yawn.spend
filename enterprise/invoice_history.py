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


def change(records, current, limit):
    """Compare adjacent checks on one accepted CUR. Never reuse a superseded export."""
    if not current or not current.get("usage") or current.get("delta") is None:
        return
    doc = current["doc"]
    previous = next((row for row in reversed(records)
                     if row["doc"]["start"] == doc["start"] and row["version"] != current.get("version")), None)
    if (not previous or previous["usage"] != current["usage"]
            or previous["scope"] != current["scope"] or previous["cost"] != current["cost"]
            or any(previous["doc"][k] != doc[k] for k in ("rule", "issuer", "payer", "ref", "end"))):
        return
    original = previous["doc"]
    cost = money(current["cost"], aggregate=True)
    over = cost - money(limit)
    prior = money(original["before"]) - cost
    gap = money(doc["before"]) - cost
    distance = abs(prior) - abs(gap)
    crossed = prior * gap < 0
    label = "Gap narrowed" if distance > 0 else "Gap widened" if distance < 0 else "Gap size unchanged"
    rows = [
        ("Earlier pretax invoice", display(money(original["before"]))),
        ("Revised pretax invoice", display(money(doc["before"]))),
        ("Earlier gap", signed(prior)),
        (label, display(abs(distance))),
        ("Remaining gap", signed(gap)),
        ("Tax change", signed(money(doc["tax"]) - money(original["tax"]))),
        ("Invoice change including tax", signed(money(doc["total"]) - money(original["total"]))),
    ]
    return dict(rows=rows, before=previous["version"], after=current.get("version"),
                original_digest=original["digest"], crossed=crossed,
                budget=display(money(limit)), gap=signed(gap),
                budget_delta=display(abs(over)), position="over" if over > 0 else "under" if over < 0 else "at")


def change_lines(change):
    if not change:
        return []
    lines = ["", f"Invoice correction · v{change['before']} → v{change['after']} · same cost export",
             "Prior JSON SHA-256 " + change["original_digest"]]
    lines.extend(f"{label} · USD {value}" for label, value in change["rows"])
    if change["crossed"]:
        lines.append("The pretax gap reversed direction.")
    lines.extend([f"Separate usage budget · USD {change['budget']} · " + (
        "at budget" if change["position"] == "at" else f"USD {change['budget_delta']} {change['position']} budget"),
        "Tax and budget variance are separate from the pretax difference. No savings inferred.", ""])
    return lines
