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
