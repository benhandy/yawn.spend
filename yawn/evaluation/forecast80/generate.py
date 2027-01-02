"""Independent synthetic demand, contract, publication and outcome ledgers."""
import json
import random
from datetime import date, timedelta
from pathlib import Path

DAY = 1440
HOURS = (0, 1, 6, 12, 24, 48, 72, 120, 168, 240, 336)
FAMILIES = ("steady", "rollout", "launch", "agent", "pipeline", "batch", "sandbox",
            "offices", "season", "close", "sunset", "blip", "tier", "repricing",
            "pool", "surprise")


def demand(rng, family, size, start, base):
    onset = rng.randint(5, size - 6)
    phase = rng.randrange(9)
    queue = 0
    for i in range(size):
        weekday = (start.weekday() + i) % 7
        live = i >= onset
        # Variable utilisation, batched jobs and a capacity-constrained work queue.
        queue += rng.randint(0, 200)
        served = min(queue, 125 if weekday < 5 else 25)
        queue -= served
        intensity = {
            "steady": 100, "rollout": 48 + i * 112 // size,
            "launch": 157 if live else 55, "agent": min(240, 48 + max(0, i-onset)*17),
            "pipeline": 35 + served, "batch": 76 + 390*(0 <= i-onset < 2),
            "sandbox": rng.choice([12, 25, 65, 95, 290]),
            "offices": 132 if weekday < 5 else 17,
            "season": (42, 53, 68, 130, 165, 189, 126, 77, 52)[(i+phase) % 9],
            "close": 78 + 182*(size-i <= 4), "sunset": 8 if live else 162,
            "blip": 85 + 425*(i == onset), "tier": 100,
            "repricing": 144 if live else 78, "pool": 48 + served//2, "surprise": 81,
        }[family]
        yield base * intensity * rng.randint(79, 121) // 10000


def charges(amounts, family, base, terms, limit):
    remaining = base * 7 if terms != "usage" else 0
    spent = 0
    for i, amount in enumerate(amounts):
        covered = min(amount, remaining)
        remaining -= covered
        cost = amount - covered
        if family == "tier" and spent > base*16:
            cost = cost*3//2
        fixed = base*6 if i == 0 and terms == "prepaid" else 0
        actual = min(cost + fixed, limit - spent)
        spent += actual
        yield actual, cost + fixed - actual, actual - min(actual, fixed)


def panel(seed, businesses, year):
    rng = random.Random(seed)
    for business in range(businesses):
        family = FAMILIES[business % len(FAMILIES)]
        base = rng.choice([3100, 53600, 221000, 790000]) * rng.randint(75, 125)//100
        start = date(year, 1, 1) + timedelta(days=rng.randrange(50))
        size = rng.choice([28, 29, 30, 31, 35])
        terms = rng.choice(["usage"]*6 + ["credits", "prepaid"])
        hard = rng.randrange(12) == 0
        discretionary = rng.randrange(3) == 0
        feed = rng.choice(["daily"]*6 + ["outage", "lag", "gaps", "patchy"])
        hours = rng.choice(HOURS)
        threshold = rng.choice([75, 80, 90, 95, 100])
        # Historical export predates monitored cycles. It is supplied only to the
        # historical benchmark in a separate information-advantage comparison.
        history = [v for v, _, _ in charges(demand(rng, family, size, start-timedelta(days=size), base),
                                             family, base, terms, 10**15)]
        for cycle in range(4):
            start += timedelta(days=size)
            budget = base * size * rng.randint(68, 132)//100
            rows = list(demand(rng, family, size, start, base))
            when = [i*DAY+rng.randint(470, 1310) for i in range(size)]
            gap = rng.randint(2, size-4)
            published = []
            for i in range(size):
                late = ((feed == "lag") or (feed == "patchy" and rng.randrange(3) == 0))
                missing = feed == "gaps" and i == gap
                published.append((i+1)*DAY + rng.randint(5, 160) + late*DAY + missing*90*DAY)
            case = dict(business=business, family=family, account=cycle % 2, start=str(start),
                        size=size, budget=budget, terms=terms, feed=feed, hard=hard, history=history,
                        occurrence=when, published=published, threshold=threshold,
                        outage=list(range(gap, gap+4)) if feed == "outage" else [],
                        correction=rng.choice([-1, -1, gap]), duplicate=rng.randrange(1, size),
                        hours=hours, delivery=rng.choice([5, 30, 120, 360]), miss=gap,
                        office=rng.choice([8, 11, 15]), discretionary=discretionary)
            if family == "surprise":
                if cycle % 2 == 0:
                    twin = case, rows.copy()
                else:
                    case, rows = twin
                    rows[-1] += case["budget"]
            bill = list(charges(rows, family, base, terms, case["budget"] if hard else 10**15))
            ledger, blocked, variable = zip(*bill)
            label = f"{year}-{business}-{cycle}"
            crossing = next((t for j, t in enumerate(case["occurrence"])
                             if sum(ledger[:j+1]) > case["budget"]), None)
            yield dict(case, id=label, ledger=ledger), dict(id=label, total=sum(ledger),
                       crossing=crossing, blocked=sum(blocked),
                       flexible=variable if discretionary else [0]*size)


if __name__ == "__main__":
    for split, seed, n, year in (("validation", 812037, 128, 2032), ("holdout", 3398041, 576, 2034)):
        for suffix, lines in zip(("", ".truth"), zip(*panel(seed, n, year))):
            Path(split+suffix+".jsonl").write_text("".join(json.dumps(x, sort_keys=True)+"\n" for x in lines))
