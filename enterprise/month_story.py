"""Closed-month findings. Every value comes from the accepted ledger or its control."""
from datetime import date
from decimal import Decimal
from fractions import Fraction
from . import full_history
from .invoice_history import signed
from evidence.ingest import display, money


def usd(value):
    whole, dot, tail = value.partition(".")
    digits = whole.lstrip("+-")
    return whole[:-len(digits)] + format(int(digits), ",") + (dot + tail if tail.strip("0") else "") + " USD"


def month(report):
    return date.fromisoformat(report["start"]).strftime("%B %Y")


def select(report, key):
    return [g for g in report["groups"] if key == "all" or key == g["category"]]


def findings(r, invoice, prior):
    full_history.require_identity(r)
    if prior:
        full_history.require_identity(prior.summary)
    items = []
    ai = select(r, "ai")
    movement = full_history.trend(r, prior)
    diff = full_history.compare_invoice(r, invoice) if invoice else None
    action = "Keep this review and bring next month’s export with the same accounts and services."
    risk = []
    follow_up = ""
    if r["gaps"]:
        risk.append("Missing usage days. Check date filters before comparing months.")
    if r.get("interval_gaps"):
        risk.append("Uncovered AWS intervals. Check UTC start and end times in the original delivery.")
    if r["multi"]:
        risk.append("Linked accounts. Confirm consolidated billing scope.")
    if r["exceptions"]:
        risk.append("Separate postings. Inspect each credit, tax or adjustment even when they cancel.")
    if not r["ref"]:
        risk.append("Check the EA cost basis. Actual and amortized files share this layout.")
    if risk:
        action = risk[0]
    elif diff is None:
        action = "Check the original invoice before tax against the submitted costs."
    elif diff != "0":
        action = "Check for omitted services, filters and rate adjustments before assigning the difference."
    elif select(r, "unknown"):
        action = "Ask the service owner which unclassified costs support AI."

    def add(key, title, value, text, why, scope="all", **extra):
        items.append(dict(key=key, title=title, value=value, text=text, why=why,
                          scope=scope, **extra))

    if invoice:
        direction = "above" if Decimal(diff) > 0 else "below"
        add("invoice", "Invoice gap" if diff != "0" else "Invoice check", usd(diff),
            "The invoice agrees before tax." if diff == "0" else
            f"The invoice is {direction} reported costs before tax. The cause is unknown.",
            f"{usd(invoice['before'])} before tax less {usd(r['total'])} reported. "
            "Agreement cannot establish completeness, payment or authenticity." if diff == "0" else
            f"{usd(invoice['before'])} before tax less {usd(r['total'])} reported. Check export filters first.",
            urgent=diff != "0", bars=[("Reported", r["total"]), ("Before tax", invoice["before"])])
    elif risk:
        add("limits", "Reported costs only", usd(r["total"]), " ".join(risk),
            "Sum of the supplied rows. No missing days counted as zero. Invoice check unavailable.", urgent=True)

    if ai:
        label = "AmazonBedrock" if r["provider"] == "AWS" else "Azure OpenAI"
        add("ai", "Direct AI usage", usd(r["ai"]), f"{label} usage in {month(r)}.",
            "Only explicitly labeled usage rows count. Infrastructure and unclassified costs may also support AI.",
            "ai")
        if not risk and Decimal(r["total"]) > 0 and all(Decimal(r[k]) >= 0 for k in ("other", "unknown")):
            share = 1000 * Fraction(r["ai"]) / Fraction(r["total"])
            # Do not round a small nonzero share to zero or a partial share to 100%.
            if 0 < round(share) < 1000 or share in (0, 1000):
                ticks = round(share)
                items[-1].update(share=(ticks, f"{ticks//10}.{ticks%10}"),
                                 why=items[-1]["why"] + f" Share of {usd(r['total'])}, rounded to 0.1%.")
    elif r["ref"]:
        add("absent", "Direct AI usage", "Unknown", "No direct AI labels in this export.",
            "The supplied services cannot establish zero AI spending.")

    if movement and "change" in movement and ai:
        old = prior.summary
        delta = movement["change"]
        direction = "rose" if Decimal(delta) > 0 else "fell" if Decimal(delta) < 0 else "held steady"
        add("change", "Month to month", usd(delta), f"Direct AI usage costs {direction} since {month(old)}.",
            f"{usd(r['ai'])} less {usd(old['ai'])}. Same observed scope, {movement['days'][1]} versus "
            f"{movement['days'][0]} days. Totals alone cannot separate price from volume.",
            "ai", previous=True, bars=[(month(old), old["ai"]), (month(r), r["ai"])])
        before = {full_history.group_key(g): g for g in select(old, "ai")}
        changes = []
        for g in ai:
            previous = before[full_history.group_key(g)]
            change = money(g["amount"], aggregate=True) - money(previous["amount"], aggregate=True)
            if change:
                changes.append((abs(change), g, previous, change))
        if changes:
            _, g, previous, change = max(changes, key=lambda entry: entry[0])
            add("driver", "Largest direct AI movement", usd(signed(change)),
                f"{g['service']} · {g['account']}.",
                "Largest absolute change among direct AI groups. This identifies where costs moved, not why.",
                "ai", previous=True, group=full_history.group_key(g),
                bars=[(month(old), previous["amount"]), (month(r), g["amount"])])
            follow_up = f"Compare usage volume and unit rates for {g['service']} in {g['account']}."
            if g.get("step"):
                step = g["step"]
                when = date.fromisoformat(r["start"]).strftime("%B") + f" {step['day']}"
                before_day, after_day = step["before"], step["after"]
                after_count = int(r["end"][-2:]) - step["day"] + 1
                after_total = money(after_day, aggregate=True) * after_count
                items[-1].update(daily_shift=True, title="Where costs shifted", value=when,
                    text=f"{g['service']} · {g['account']} moved from {usd(before_day)} to {usd(after_day)} a day.",
                    why=f"{after_count} days from {when} totaled {usd(display(after_total))}. "
                    f"The group changed by {usd(signed(change))} month to month. "
                    "Every observed day on each side had the same respective total. The cause is unknown.",
                    bars=[("Before " + when, before_day), ("From " + when, after_day)])
                follow_up = f"Check {g['account']} usage volume and unit rates around {when}."
            if diff == "0" and not select(r, "unknown"):
                action, follow_up = follow_up, ""
        # A fall in infrastructure is separate from the change in direct AI.
        if select(r, "other"):
            other = money(r["other"], aggregate=True) - money(old["other"], aggregate=True)
            if other:
                add("infrastructure", "Infrastructure change", usd(signed(other)),
                    "Infrastructure moved in the opposite direction." if other * Decimal(delta) < 0
                    else "Infrastructure is separate from direct AI.",
                    "Compute and storage may support AI. Their purpose is unknown.",
                    "other", previous=True, bars=[(month(old), old["other"]), (month(r), r["other"])])
    elif prior and ai:
        add("scope", "Month to month", "On hold", "The previous month isn’t comparable.",
            "Check identity, service and meter coverage, dates and separate postings. Missing services aren’t zeros.",
            previous=True)

    if not risk:
        add("total", "All reported services", usd(r["total"]), "Costs across the entire submitted export.",
            "Includes every submitted service. Check for excluded files and filters.",
            bars=[(label, r[key]) for label, key in (("Direct AI", "ai"), ("Infrastructure", "other"),
                                                        ("Unclassified", "unknown")) if select(r, key)])
    if select(r, "unknown"):
        add("unknown", "Unclassified usage", usd(r["unknown"]), "These services need a closer look.",
            "No AI allocation assumed for unfamiliar services.", "unknown")
    if not invoice and not risk:
        add("unchecked", "Invoice check", "Pending", "No invoice checked for this revision.",
            "Compare the original invoice with the full report before tax.")
    if invoice and diff == "0":
        items.append(items.pop(0))
    for n, item in enumerate(items, 1):
        item["number"] = n
        values = item.pop("bars", [])
        high = max((abs(Decimal(v)) for _, v in values), default=0)
        item["bars"] = [(label, usd(v), int(abs(Decimal(v))*1000/high) if high else 0)
                        for label, v in values]
    lookup = {f["key"]: f for f in items}
    return dict(items_list=items, action=action, follow_up=follow_up, month=month(r),
                lookup=lookup, movement=movement)


def groups(report, item):
    return [g for g in select(report, item["scope"])
            if "group" not in item or full_history.group_key(g) == item["group"]]


def summary(story):
    return "\n".join([f"[{f['number']}] {f['title']} · {f['value']} — {f['text']}"
                      for f in story["items_list"]] + ["Next · " + story["action"], story["follow_up"], ""])


def evidence(report, item, block_at, page=None):
    """Open just one compressed block. Older indexes use sequential paging."""
    selected = groups(report, item)
    indexes = {g["index"] for g in selected}
    mask = 0
    for g in selected:
        if "blocks" not in g:
            mask = (1 << ((report["count"]+249)//250)) - 1
            break
        mask |= int(g["blocks"], 16)
    pages = [i for i in range(mask.bit_length()) if mask & (1 << i)]
    if page is None:
        page = (min(g["first"] for g in selected)-2)//250
    if page not in pages:
        raise ValueError("Unknown source page.")
    records = []
    for row in full_history.page_rows(block_at(page)):
        if row[1] in indexes:
            measurement = row[6] if len(row) > 6 else None
            records.append((full_history.coordinate(report, row[0]), report["groups"][row[1]],
                            *row[2:5], measurement, row[5]))
    i = pages.index(page)
    return dict(records=records, count=sum(g["count"] for g in selected),
                page=i+1, pages=len(pages), back=pages[i-1] if i else None,
                more=pages[i+1] if i+1 < len(pages) else None)
