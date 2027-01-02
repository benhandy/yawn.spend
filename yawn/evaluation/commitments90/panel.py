"""Seeded synthetic histories. Monetary units are whole USD cents."""
from random import Random


def _setup(r, family):
    base = r.randint(40, 1600) * 100
    if family == "training":
        dates = [r.randint(9, 30)]
    elif family == "reserved":
        dates = sorted(r.sample(range(9, 31), r.randint(2, 6)))
    elif family == "weekly":
        dates = list(range(r.randint(9, 15), 31, 7))
    else:
        end = r.randint(23, 30)
        dates = list(range(end - r.randint(1, 4), end + 1))
    size = r.randint(35, 200) if len(dates) == 1 else r.randint(18, 82)
    plans = [(d, base * size * r.randint(85, 115) // 1000) for d in dates]
    offset = r.randrange(7)
    weekend = r.randint(25, 90)
    ordinary = [base * (weekend if (d + offset) % 7 >= 5 else 100) // 100
                for d in range(1, 31)]
    budget = sum(ordinary) + sum(max(0, floor - ordinary[d-1]) for d, floor in plans)
    limit = max(1, (budget * r.randint(78, 130) + 500000) // 1000000) * 10000
    return base, ordinary, plans, limit


def _actual(r, family, base, ordinary, plans):
    slope = r.randint(-25, 50)
    shift = r.randint(-12, 12)
    amounts = [cost * (100 + shift + slope*i//29 + r.randint(-19, 19)) // 100
               for i, cost in enumerate(ordinary)]
    if r.randrange(3) == 0:
        amounts[r.randrange(30)] += base * r.randint(1, 9)
    for d, floor in plans:
        if family == "reserved":
            actual = floor * r.randint(100, 112) // 100
        elif r.randrange(7) == 0:
            continue
        else:
            actual = floor * r.randint(66, 149) // 100
        amounts[d-1] = max(amounts[d-1], actual)
    return amounts


def _feed(r, truth, provisional):
    start = r.randint(5, 24)
    gap = range(start, start + r.randint(2, 6))
    lag = r.randint(0, 3)
    final = 30 + lag + r.randint(1, 5)
    correction = r.randrange(12)
    factor = r.choice((55, 80, 121, 158))
    releases = []
    for day in range(1 + lag, final + 1):
        if day in gap:
            continue
        snapshot = truth[:day-lag]
        if provisional and correction < len(snapshot) and day < final:
            snapshot[correction] = snapshot[correction] * factor // 100
        if not releases or releases[-1][1] != snapshot:
            releases.append((day, snapshot))
    return releases


def cases():
    for i in range(400):
        family = ("training", "reserved", "weekly", "batch")[i % 4]
        base, ordinary, plans, limit = _setup(Random(31000+i), family)
        truth = _actual(Random(41000+i), family, base, ordinary, plans)
        releases = _feed(Random(51000+i), truth, i % 8 < 4)
        yield dict(id=f"schedule-{i:03}", family=family, limit=limit,
                   truth=truth, releases=releases, plans=plans)
