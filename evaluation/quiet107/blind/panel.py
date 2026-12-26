"""Independent, forward-generated, synthetic spending and reporting histories."""
import datetime as dt
import json
from random import Random


def generate(index):
    r = Random(9627511403 + index)
    pair = index >= 2000
    profile = "fork" if pair else r.choice([
        "steady", "ramp", "week", "step", "spike", "batch", "launch", "rare", "rare", "level",
    ])
    n = r.choice([10, 14, 21, 28, 28, 29, 30, 30, 31, 31, 35, 42, 60, 90])
    start = dt.date(2024, 1, 1) + dt.timedelta(days=r.randrange(1200))

    def day(i):
        return str(start + dt.timedelta(days=i))

    usd = r.randrange(5) < 3
    digits = 2 if usd else 6
    scale = 10**digits

    def amount(units):
        return f"{units // scale}.{units % scale:0{digits}d}"

    # Select allowance, operating envelope and scheduled minimums before sampling activity.
    daily = scale * r.choice([6, 19, 45, 80, 250, 400, 1200, 5000])
    budget = daily * n
    policy = dict(scope="Operations", kind="USD" if usd else "credits",
                  rate="" if usd else r.choice(["", "0.0325", "0.000000097"]),
                  start=day(0), end=day(n-1), limit=amount(budget), paused=False,
                  threshold=r.choice([70, 80, 85, 90, 90, 95, 100]),
                  freshness=r.choice([0, 0, 0, 1, 2, 4]), lead_days=r.choice([0, 1, 3, 3, 3, 5, 7, 14]))
    plan = {}
    if not pair and profile != "rare" and r.randrange(5) == 0:
        for i in r.sample(range(n//2, n), r.randint(1, min(4, n//2))):
            plan[i] = daily * r.randint(2, 9)
        policy["plans"] = {day(i): dict(amount=amount(x), type=r.choice(["Commitment", "Workload"]),
                                        label="Batch compute") for i, x in sorted(plan.items())}
    base = r.randint(50, 119)
    if profile == "rare":
        base = r.randint(45, 70)
    if profile == "level":
        base = r.choice([70, 90, 100, 101, 110, 130])
    boundary = r.randint(n//3, 2*n//3)
    rate = r.randint(110, 135)
    burst = r.randrange(1, n)
    slope = r.randint(15, 95)
    spend = []
    for i in range(n):
        value = base
        if profile == "step" and i >= boundary:
            value += slope
        if profile == "spike" and i == burst:
            value += r.randint(200, 1400)
        if profile == "ramp":
            value += slope*i//n
        if profile == "week" and (start.weekday()+i) % 7 >= 5:
            value //= 5
        if profile == "launch" and i < boundary:
            value += slope
        if profile == "batch":
            value = 0 if i % 5 else value*5
        if profile == "rare" and i == burst:
            value += r.choice([100, 200, 300, 500, 1200])
        if pair:
            value = rate
        units = daily*value//100
        if profile not in {"level", "fork"}:
            units = max(0, units + r.randint(-units//4, units//4))
        if i in plan and r.randrange(6):
            units = max(units, plan[i])
        spend.append(units)

    cadence = r.choice([1, 1, 1, 1, 2, 3, 5, 7])
    gap = r.choice([0, 0, 1, 2, 4, 7])
    stop = r.randint(2, n-2)
    hour = r.choice([1, 6, 9, 14, 19, 23])
    checks = []
    through = 0
    for t in range(1, n+1):
        if t != n and r.randrange(12) == 0:
            continue
        if t == n or (t % cadence == 0 and not stop <= t < stop+gap):
            through = t
        checks.append([t, hour, through])
    # Errors affect already submitted usage. Corrected at a later check, always by close.
    error = None
    possible = [j for j, (_, _, count) in enumerate(checks[:-1]) if 1 <= count <= n//2]
    if possible and r.randrange(5) == 0:
        j = r.choice(possible)
        pos = r.randrange(checks[j][2])
        until = checks[min(j+r.randint(1, 4), len(checks)-1)][0]
        error = [pos, until, amount(spend[pos]//2 if spend[pos] and r.randrange(2) else spend[pos]+daily*2)]

    for branch in (["a", "b"] if pair else [""]):
        actual = spend.copy()
        if branch == "a":
            actual[boundary:] = [daily//10]*(n-boundary)
        if pair:
            assert (sum(actual) > budget) == (branch == "b")
        yield dict(id=f"{index:04}{branch}", profile=profile, cadence=cadence, gap=gap,
                   fork=boundary if pair else None, policy=policy, checks=checks,
                   error=error, amounts=list(map(amount, actual)))


def cases():
    for index in range(2200):
        yield from generate(index)


if __name__ == "__main__":
    for case in cases():
        print(json.dumps(case, separators=(",", ":"), sort_keys=True))
