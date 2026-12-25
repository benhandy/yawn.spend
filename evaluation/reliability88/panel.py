"""Independent synthetic panel. Day n is the UTC boundary after service day n.
Each publication replaces the full visible prefix. All amounts are integer cents.
"""
from itertools import accumulate

FAMILIES = ("early", "gradual", "abrupt", "seasonal", "flat", "equality",
            "late", "intermittent")


def crossing(values, limit):
    return next((i for i, total in enumerate(accumulate(values)) if total > limit), None)


def _curve(family, k):
    unit = 97 + 41 * k
    values = []
    for i in range(30):
        base = unit + (17 * i + 13 * k) % 37
        values.append({
            "early": base * (10 if i < 2 + k % 5 else 1),
            "gradual": base + unit * i // (2 + k % 6),
            "abrupt": base * (1 if i < 5 + k else 6 + k % 5),
            "seasonal": base * (1, 2, 3, 4, 7, 1, 1)[(i + k) % 7],
            "flat": unit,
            "equality": base,
            "late": base * (15 if i >= 29 - k % 4 else 1),
            "intermittent": base * 5 if (i + k) % (3 + k % 4) == 0 else 0,
        }[family])
    # Include budgets that are never exceeded and exact equality at month end.
    if family == "equality":
        limit = sum(values[:30 if k % 2 else 7 + k])
    else:
        limit = sum(values) * (31, 55, 78, 96, 115)[k % 5] // 100
    return values, limit


def _timeline(values, k, mode):
    delayed = mode in ("delayed", "combined")
    corrected = mode in ("corrected", "combined")
    releases = []
    visible = 0
    for day in range(1, 39):
        lag = (1, 2, 4, 3, 1, 1, 2)[(day + k) % 7] if delayed else 0
        visible = min(30, max(visible, day - lag))
        snapshot = values[:visible]
        if corrected:
            # Both upward and downward corrections to already posted charges.
            for start, end, settled in ((0, 7, 12 + k % 5), (20, 30, 33 + k % 6)):
                if day < settled:
                    for i in range(start, min(end, visible)):
                        snapshot[i] = values[i] * (3 if (start // 20 + k) % 2 else 1) // 2
        if snapshot and (not releases or releases[-1][1] != snapshot):
            releases.append((day, snapshot))
    return releases


def cases():
    for family in FAMILIES:
        for k in range(20):
            values, limit = _curve(family, k)
            for mode in ("clean", "delayed", "corrected", "combined"):
                yield dict(id=f"{family}-{k:02d}", family=family, mode=mode,
                           limit=limit, truth=values.copy(), releases=_timeline(values, k, mode))
