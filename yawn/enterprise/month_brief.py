"""Presentation facts derived from the same accepted month and comparison."""
from fractions import Fraction

from . import full_history


def relative(current, prior):
    """Show a tenth of a percent only for comparable positive bases."""
    base = Fraction(prior)
    if base <= 0:
        return ""
    delta = (Fraction(current) - base) / base
    ticks = round(1000 * abs(delta))
    if not ticks or ticks == 1000 and abs(delta) != 1:
        return ""
    return f"{ticks//10:,}.{ticks%10}% {'higher' if delta > 0 else 'lower'}"


def illustrate(story, report, prior):
    lookup = story["lookup"]
    if "change" in lookup:
        lookup["change"]["relative"] = relative(report["ai"], prior.summary["ai"])
    driver = lookup.get("driver")
    if driver:
        group = next(g for g in report["groups"] if full_history.group_key(g) == driver["group"])
        step = group.get("step")
        if step:
            # Only daily_step's complete, constant runs qualify. Otherwise use the
            # original two-period comparison, never a reconstructed time series.
            driver["days"] = [
                (day, driver["bars"][int(day >= step["day"])][2])
                for day in range(1, int(report["end"][-2:]) + 1)
            ]


def revisit(session, seat, menu, selected, basis):
    """A session bookmark is only a hint. Never use it to authorize or load evidence."""
    key = "monthly_bookmark"
    last = session.get(key)
    bookmark = [seat.pk, selected.pk, basis]
    if last == bookmark:
        return
    session[key] = bookmark
    if not last or last[0] != seat.pk:
        return
    old = next((row for row in menu if row.pk == last[1]), None)
    if not old or old.provider != selected.provider:
        return
    if old.pk == selected.pk:
        return "The previous month was updated. Review the comparison again."
    if old.month == selected.month and old.revision < selected.revision:
        return f"This review changed from v{old.revision} to v{selected.revision}. Check the revised evidence."
    if old.month < selected.month:
        return f"New month since you last opened {old.month:%B %Y} in this session."


def changed_issue(seat, ctx, inputs, reviews):
    """Explain a changed issue using its pinned reviews. Never alter issue text or eligibility."""
    from evidence.ingest import money
    from . import close_desk
    from .invoice_history import signed

    issue = ctx["last_issue"]
    if not issue or not ctx["issue_ready"]:
        return
    row = ctx["selected"]
    prior = ctx["prior"] if inputs["prior"] else None
    # Reuse the desk decision, including dependencies, reviewer access and reopened closes.
    current = next(r for r in close_desk.board(seat)["months"] if r.pk == row.pk)
    if current.wait_for_prior or (current.prior and current.prior.gap != "0"):
        ctx.update(close_step=current.prior, dependent_close=True)
    elif current.last and not current.closed:
        ctx.update(close_step=current)

    before = issue.inputs
    if not (ctx["source_changed"] or ctx["basis_changed"] or before.get("target") != inputs["target"]):
        return
    pinned = reviews.filter(provider=row.provider, pk__in=[issue.review, issue.basis]).defer("pages").in_bulk()
    original, basis = pinned.get(issue.review), pinned.get(issue.basis)
    if not original:
        return

    def movement(item, previous, saved):
        if saved["source"]["ai"] is None or not saved["prior"] or saved["prior"]["ai"] is None:
            return
        trend = full_history.trend(item.summary, previous)
        return trend.get("change") if trend else None

    def variance(item, saved):
        ai, limit = saved["source"]["ai"], saved.get("target")
        if limit and ai is not None and item.summary["comparable"]:
            return signed(money(ai, aggregate=True) - money(limit))

    changes = []
    def compare(title, old, new):
        if old != new:
            changes.append((title, old, new))

    compare(f"{row.month:%B} direct AI", before["source"]["ai"], inputs["source"]["ai"])
    if basis and prior and basis.month == prior.month:
        compare(f"{prior.month:%B} direct AI", before["prior"]["ai"], inputs["prior"]["ai"])
        compare(f"{row.month:%B} vs {prior.month:%B}", movement(original, basis, before),
                movement(row, prior, inputs))
    compare(f"{row.month:%B} target", before.get("target"), inputs["target"])
    compare(f"{row.month:%B} vs target", variance(original, before), variance(row, inputs))
    ctx["ai_changes"] = changes
    for delta in (ctx["correction"], ctx["basis_correction"]):
        if delta and changes:
            delta["unchanged"] = all(delta["old"][key] == delta["new"][key]
                                     for key in ("total", "before", "tax", "payable", "gap"))
