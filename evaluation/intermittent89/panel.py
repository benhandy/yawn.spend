"""Fixed fictional business ledgers. Monetary units are integer US cents."""
from random import Random

FAMILIES = ("steady", "office", "weekend_batch", "launch", "ramp", "wind_down",
            "incident", "seasonal", "prepaid", "intermittent")


def ledger(r, family):
    base = r.randint(350, 125000)
    weekday = r.randrange(7)
    shift = r.randint(8, 24)
    incident = r.randint(17, 29)
    result = []
    for i in range(30):
        dow = (i + weekday) % 7
        factor = {
            "steady": 100,
            "office": 130 if dow < 5 else 9,
            "weekend_batch": 320 if dow >= 5 else 27,
            "launch": 45 if i < shift else 255,
            "ramp": 15 + i * 7,
            "wind_down": 235 - i * 7,
            "incident": 1250 if i == incident else 65,
            "seasonal": 230 if abs(i - shift) <= 4 else 49,
            "prepaid": 3600 if i == shift % 5 else 42,
            "intermittent": r.choice((0, 0, 0, 25, 90, 200, 400)),
        }[family]
        noise = r.randint(95, 105) if family == "steady" else r.randint(65, 140)
        result.append(base * factor * noise // 10000)
    return result


def cases(seed=3240021):
    for n in range(400):
        r = Random(seed + 7919 * n)
        family = FAMILIES[n % len(FAMILIES)]
        truth = ledger(r, family)
        margin = r.choice((1, 3, 6, 10, 15, 25, 40))
        limit = sum(truth) * (100 + (margin if n // 10 % 2 else -margin)) // 100
        blocked = set()
        for start in (r.randint(2, 7), r.randint(12, 16), r.randint(22, 29)):
            blocked.update(range(start, start + r.randint(2, 6)))
        days = [d for d in range(1, 39) if d not in blocked]
        # Pending settlement windows are independent of polling availability.
        pending = {}
        for i, amount in enumerate(truth):
            if amount and (r.randrange(4) == 0 or (i == 29 and n % 3 == 0)):
                until = i + 1 + r.randint(2, 8)
                delta = max(1, amount * r.choice((2, 5, 10, 15, 25)) // 100)
                pending[i] = (until, amount + r.choice((-delta, delta)))
        # Ensure at least one visible adjustment even for sparse accounts.
        if not any(any(i < d < end for d in days) for i, (end, _) in pending.items()):
            i = next(i for i, value in enumerate(truth) if value)
            pending[i] = (i + 9, truth[i] + max(1, truth[i] // 10))
        for mode in ("outages", "outages_corrected"):
            releases = []
            for day in days:
                values = truth[:day]
                if mode == "outages_corrected":
                    for i, (end, provisional) in pending.items():
                        if i < day < end:
                            values[i] = provisional
                if not releases or values != releases[-1][1]:
                    releases.append((day, values))
            yield dict(id=f"acct-{n:03}", family=family, mode=mode, limit=limit,
                       truth=truth.copy(), releases=releases)


if __name__ == "__main__":
    rows = list(cases())
    assert len(rows) == 800 and rows == list(cases())
    assert len({row["id"] for row in rows}) == 400
    assert len({tuple(row["truth"]) for row in rows}) == 400
    for raw, adjusted in zip(rows[::2], rows[1::2]):
        assert all(raw[k] == adjusted[k] for k in ("id", "family", "truth", "limit"))
        assert type(raw["limit"]) is int and raw["limit"] > 0
        truth = raw["truth"]
        assert len(truth) == 30 and all(type(v) is int and v >= 0 for v in truth)
        assert raw["mode"] == "outages" and adjusted["mode"] == "outages_corrected"
        assert all(v == truth[:d] for d, v in raw["releases"])
        assert any(v != truth[:d] for d, v in adjusted["releases"])
        dates = [d for d, _ in raw["releases"]]
        assert any(b - a >= 3 for a, b in zip(dates, dates[1:]))
        assert dates == [d for d, _ in adjusted["releases"]][:len(dates)]
        for row in (raw, adjusted):
            last, old = 0, []
            for d, v in row["releases"]:
                assert last < d <= 38 and len(old) <= len(v) == min(d, 30)
                assert v and v != old and all(type(x) is int and x >= 0 for x in v)
                last, old = d, v
            assert old == truth
