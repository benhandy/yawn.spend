"""Run in each target checkout. See docs/budget/watch-priority.md."""
from datetime import date, timedelta
import hashlib
from itertools import accumulate, groupby
import json

import django
from django.conf import settings

# Import the transition in either release without a running database.
settings.configure(INSTALLED_APPS=["django.contrib.auth", "django.contrib.contenttypes", "enterprise"])
django.setup()

from enterprise.test_watch_math import chronological_panel
from enterprise.watch import _snapshot, _transition
from enterprise.watch_math import evaluate
from evaluation.forecast76.score_cycles import DIGEST, usd
from evaluation.forecast76.sealed_cycles import encoded


def original():
    for label, group in groupby(chronological_panel(), key=lambda row: row[0]):
        points = list(group)
        _, values, _, (policy, _, _) = points[0]
        yield label, values, int(policy["limit"]), [(n, args) for _, _, n, args in points]


def released(split):
    raw = encoded(split)
    assert hashlib.sha256(raw).hexdigest() == DIGEST[split]
    for record in map(json.loads, raw.splitlines()):
        start = date.fromisoformat(record["start"])
        values, cap = record["cents"], record["cap"]
        dates = [start + timedelta(days=i) for i in range(len(values))]
        policy = dict(start=str(start), end=str(dates[-1]), scope="test", kind="USD",
                      limit=usd(cap), threshold=90, freshness=0, paused=False, rate="")
        rows = [[str(day), usd(value)] for day, value in zip(dates, values)]
        points = [(n, (policy, rows[:n], dates[n])) for n in range(3, len(values))]
        yield record["id"], values, cap, points


def replay(cycles):
    output = {}
    for label, values, cap, points in cycles:
        over = next((i for i, used in enumerate(accumulate(values)) if used > cap), None)
        old = _snapshot(None)
        notices = []
        for n, args in points:
            if over is not None and n > over:
                break
            result = evaluate(*args)
            state = _transition(old, args[0], result, False)
            if state["active"] and state["notice"]:
                notices.append(n)
            old = dict(state, policy=args[0], result=result)
        output[label] = dict(over=over, notices=notices)
    return output


print(json.dumps({"original": replay(original()), **{split: replay(released(split)) for split in DIGEST}}))
