"""Owner decisions bound to a supplier, month and the exact retained evidence.

Call writers under the same workspace lock as imports, cases and brief issuance.
The register never replaces financial evidence or approves payment.
"""
from datetime import timedelta
from fractions import Fraction

from evidence.ingest import display, money
from . import full_history, month_story, ops
from .models import CloseEvent, CostReview


def events(seat, row):
    return CloseEvent.objects.filter(watch_id=seat.workspace_id, provider=row.provider,
                                     month=row.month).order_by("-pk")


def record(seat, row, kind, issue=None, **detail):
    event = CloseEvent.objects.create(watch_id=seat.workspace_id, month=row.month, provider=row.provider,
                                      review=row.pk, actor=seat.pk, issue=issue, kind=kind, detail=detail)
    ops.audit(seat, "close." + kind)
    return event


def invalidate(seat, row, reason, *, following=False):
    """Return only a closed decision to review. An unrelated month stays closed."""
    last = events(seat, row).exclude(kind="target").first()
    if last and last.kind == "closed":
        record(seat, row, "returned", last.issue, reason=reason, decision=last.pk)
    if following:
        month = (row.month.replace(day=28) + timedelta(days=4)).replace(day=1)
        later = CostReview.objects.filter(watch_id=seat.workspace_id, provider=row.provider,
                                          month=month).defer("pages").order_by("-pk").first()
        if later and full_history.trend(later.summary, row) is not None:
            invalidate(seat, later, f"{row.month:%B} comparison changed. {reason}")


def target(seat, row):
    item = events(seat, row).filter(kind="target").first()
    return item.detail["amount"] if item else None


def variance(row, limit):
    if not limit or not row.summary["comparable"] or not month_story.select(row.summary, "ai"):
        return ""
    diff = money(row.summary["ai"], aggregate=True) - money(limit)
    if not diff:
        return "On target"
    return month_story.usd(display(abs(diff))) + (" above target" if diff > 0 else " below target")


def pace(row, prior):
    """Difference in mean daily spending, with unequal months and exact zero handled explicitly."""
    movement = full_history.trend(row.summary, prior)
    if not movement or "change" not in movement or not month_story.select(row.summary, "ai"):
        return ""
    def daily(r):
        return Fraction(money(r["ai"], aggregate=True), int(r["end"][-2:]))
    delta = daily(row.summary) - daily(prior.summary)
    if not delta:
        return "Average daily direct AI spend was unchanged."
    cents = round(abs(delta) / 10**10)
    amount = month_story.usd(display(cents * 10**10)) if cents else "less than 0.01 USD"
    days = int(row.summary["end"][-2:]) - int(prior.summary["end"][-2:])
    calendar = f"{row.month:%B} had {abs(days)} {'more' if days > 0 else 'fewer'} day{'s' if abs(days) != 1 else ''}. " if days else ""
    return calendar + f"Average daily direct AI spend was {amount} {'higher' if delta > 0 else 'lower'} than in {prior.month:%B}."
