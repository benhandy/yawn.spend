"""One dedicated task pool. Shared by the static example and private planner."""
from fractions import Fraction

from forecast import DAY, Plan, amount, iso_day, pace_scenario, validate_days

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


# Aster Studio, South contract S-04 and triage log T-04 (fictional).
# Complete UTC days, including weekends. Each pair is tasks completed, credits used.
ASTER_LOG = (
    (620, 36500), (640, 38900), (720, 43000), (420, 24600), (480, 29900),
    (670, 40600), (650, 39300), (590, 34600), (610, 37700), (600, 34900),
    (460, 27700), (500, 29800), (700, 42400), (670, 39600), (680, 40300),
    (650, 39000), (660, 40000), (480, 29200),
)
ASTER = dict(
    pool="South · Inbox triage", source="Aster Studio · S-04 contract + T-04 task log",
    start="2026-04-01", through="2026-04-18", end="2026-04-30",
    allowance="1200000", price="0.025", used="648000", completed="10800",
)


def aster_rows():
    start = iso_day(ASTER["start"])
    rows = [(start + i * DAY, tasks, credits) for i, (tasks, credits) in enumerate(ASTER_LOG)]
    credits = validate_days(((day, n) for day, _, n in rows), start, iso_day(ASTER["through"]) + DAY)
    if sum(credits) != int(ASTER["used"]) or sum(row[1] for row in rows) != int(ASTER["completed"]):
        raise ValueError("Aster log differs from the reported totals.")
    return rows


def number(value, places=2, *, money=False):
    """Nearest, ties to even. Never display a small positive value as zero."""
    scale = 10**places
    scaled = round(value * scale)
    if value > 0 and not scaled:
        return "<0." + "0" * (places - 1) + "1"
    whole, units = divmod(scaled, scale)
    text = f"{whole:,}.{units:0{places}d}"
    return text if money else text.rstrip("0").rstrip(".")


def exact(value):
    """Show whole numbers and short decimals directly, otherwise a fraction."""
    return number(value, 6) if (value * 10**6).denominator == 1 else str(value)


def calculate(data, growth):
    """Inputs are validated by the private form or fixed in the public example."""
    start, through, end = (iso_day(data[key]) for key in ("start", "through", "end"))
    elapsed = (through - start).days + 1
    left = (end - through).days
    used = amount(data["used"], "Credits used")
    completed = int(data["completed"])
    pool = amount(data["allowance"], "Included credits")
    if min(elapsed, left, used, completed, pool) <= 0 or growth not in range(-100, 101, 5):
        raise ValueError("Check the window, allowance, usage, task count and workload change.")
    rate = amount(data["price"], "Overage rate") if data["price"] else None
    plan = Plan(start, end, pool, rate or Fraction(0), elapsed)
    remaining = max(0, pool - used)
    unit = used / completed
    tasks_left = remaining // unit
    pace = Fraction(completed, elapsed)

    # Constant scale while dragging. The largest allowed scenario is +100%.
    scale = max(pool, used + 2 * pace * unit * left)

    def width(value):
        return round(1000 * value / scale)

    def estimate(percent):
        tasks_day = pace * Fraction(100 + percent, 100)
        case = pace_scenario(plan, used, tasks_day * unit, through + DAY, "Workload")
        excess = max(0, case.end_total - pool)
        if used > pool:
            first_over = "Already over"
            timing = "The log total is already above the allowance. The first crossing date is unknown."
        elif case.first_over:
            day = case.first_over
            first_over = f"{day.day} {MONTHS[day.month - 1]} {day.year}"
            days = (day - through).days - 1
            prior = remaining - days * case.pace
            unit_name = "day" if days == 1 else "days"
            timing = (f"After {days} full forecast {unit_name} the balance is {exact(prior)} credits. "
                      f"The next day takes usage over the allowance on {first_over}." if days else
                      f"The first forecast day takes usage over the allowance on {first_over}.")
        else:
            first_over = "Within allowance"
            timing = "The last credit is used at cycle end." if case.end_total == pool else (
                "The allowance covers the projected work through cycle end.")
            if used == pool:
                timing = "The last credit is already used. This scenario adds no work."
        if used > pool:
            balance_math = f"{exact(case.end_total)} total − {exact(pool)} included = {exact(excess)} credits over."
        elif excess:
            balance_math = (f"{exact(case.end_total - used)} needed − {exact(remaining)} remaining "
                            f"= {exact(excess)} credits over.")
        else:
            balance_math = (f"{exact(remaining)} remaining − {exact(case.end_total - used)} needed "
                            f"= {exact(pool - case.end_total)} credits left.")
        return dict(
            growth=f"{percent:+d}%" if percent else "0%",
            tasks_day=number(tasks_day), tasks=number(tasks_day * left),
            outside=number(max(0, tasks_day * left - tasks_left)),
            total=number(case.end_total), excess=number(excess),
            balance=number(abs(case.end_total - pool)),
            direction="over" if excess else "left",
            first_over=first_over,
            cost=number(case.over_cost, money=True) if rate is not None else None,
            width=width(case.end_total), excess_width=width(excess),
            exact_total=str(case.end_total),
            exact_cost=str(case.over_cost) if rate is not None else None,
            fits=case.end_total <= pool, timing=timing,
            factor=number(Fraction(100 + percent, 100)),
            pace_exact=exact(tasks_day), daily_exact=exact(case.pace),
            future_exact=exact(case.end_total - used), excess_exact=exact(excess),
            balance_math=balance_math,
            total_exact=exact(case.end_total),
            charge_exact=exact(case.over_cost) if rate is not None else None,
        )

    return dict(
        start=start, through=through, end=end, elapsed=elapsed, days_left=left,
        current_width=width(used), allowance_width=width(pool),
        allowance=number(pool, 6), used=number(used, 6), remaining=number(remaining, 6),
        utilization=number(100 * used / pool), over=used > pool, completed=number(completed),
        tasks_left=number(tasks_left), daily_limit=number(tasks_left // left),
        credits_per_task=number(unit), credits_day=number(used / elapsed),
        unit_exact=exact(unit), pace_exact=exact(pace),
        baseline=estimate(0), scenario=estimate(growth),
    )
