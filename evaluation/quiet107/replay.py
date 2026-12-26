"""Replay original timed histories without giving the decision code outcome data."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from itertools import accumulate
import json
from pathlib import Path
import sys

from enterprise import freshness, watch_math, watch_priority
from evaluation.lead106.blind.generator import cases
from evaluation.lead106.confirm.generate import panel

DAY = timedelta(days=1)
START = (datetime(2028, 2, 14, 12, tzinfo=timezone.utc),
         datetime(2029, 3, 26, 12, tzinfo=timezone.utc))


def stream(base, unit, limit, releases):
    scale = 100 if unit == "USD" else 1000000

    def amount(n):
        return f"{n//scale}.{n%scale:0{2 if scale == 100 else 6}d}"

    policy = dict(scope="Sample", start=str(base.date()), end=str((base + 29*DAY).date()),
                  limit=amount(limit), threshold=95, lead_days=3, kind=unit, rate="", paused=False,
                  freshness=0, interval=1440, export_time="06:00", regular_read="12:00")
    deliveries = iter((base.replace(hour=0) + d*DAY + timedelta(minutes=m[0] if m else 360), values)
                      for d, *m, values in releases)
    pending = next(deliveries, None)
    read = watch = base
    rows = []
    while read <= base + 38*DAY or watch and watch <= base + 38*DAY:
        now = min(read, watch) if watch else read
        delivered = False
        if read == now:
            if pending and pending[0] <= now:
                rows = [[str((base + i*DAY).date()), amount(v)] for i, v in enumerate(pending[1])]
                pending = next(deliveries, None)
                delivered = True
            read = freshness.next_read(policy, now, rows[-1][0] if rows else "")
        if delivered or watch == now:
            result = watch_math.evaluate(policy, rows, now.date())
            watch = None if result["status"] == "closed" else freshness.next_check(policy, now)
            yield policy, now, rows, result
    assert pending is None


def simulate(visible, quiet):
    old = dict(policy={}, result={}, peak=0, active=False, acknowledged=False, rows=[])
    events = []
    for policy, now, rows, result in visible:
        if quiet:
            policy = policy | dict(quiet_repeats=True)
        changed = (policy, rows, result) != (old["policy"], old["rows"], old["result"])
        if not changed:
            continue
        corrected = rows[:len(old["rows"])] != old["rows"]
        state = watch_priority.transition(old, policy, result, corrected)
        if corrected:
            assert state["notice"].startswith("Corrected evidence")
        status = result["status"]
        old = dict(state, policy=policy, result=result, rows=rows)
        events.append(dict(at=now.isoformat(), days=len(rows), through=result["through"],
                           status=status, notice=state["notice"], reason=state["rationale"],
                           used=result["used"], method=result["method"], corrected=corrected,
                           selected=result["outlook_exact"], recent=result["projected_exact"],
                           date=result["outlook_crossing"], pace_date=result["crossing"],
                           urgent=result["urgent"], reached=result["reached"]))
    return events


def projections(events):
    return [e for e in events if e["notice"] and e["status"] == "projected"]


def score(case, base):
    visible = list(stream(base, case["kind"], case["limit"], case["releases"]))
    a, b = (simulate(visible, quiet) for quiet in (False, True))
    assert len(a) == len(b)
    notices = projections(a)
    candidate = projections(b)
    assert [x["at"] for x in notices[:1]] == [x["at"] for x in candidate[:1]]
    for original, proposed in zip(a, b):
        assert original["at"] == proposed["at"]
        if original["notice"] != proposed["notice"]:
            assert original in notices[1:] and not proposed["notice"]
            original.update(removed=True, explanation=proposed["reason"])
    actual = list(accumulate(case["truth"]))
    crossing = next((i for i, v in enumerate(actual) if v > case["limit"]), None)
    lead = None
    if crossing is not None and notices:
        lead = ((base.replace(hour=0) + crossing*DAY - datetime.fromisoformat(notices[0]["at"]))
                // timedelta(hours=1))
    return dict(id=case["id"], family=case["family"], mode=case["mode"], unit=case["kind"],
                limit=case["limit"], close=actual[-1], crossing=crossing, hours=lead,
                before=len(notices), after=len(candidate), events=a)


def totals(records, key):
    counts = Counter()
    for row in records:
        count = row[key]
        if row["crossing"] is None:
            counts["fp"] += bool(count)
            counts["false_notices"] += count
        else:
            counts["over"] += 1
            counts["tp"] += bool(count)
            for days in (1, 3, 7):
                counts[f"d{days}"] += row["hours"] is not None and row["hours"] > (days-1)*24
        counts["repeats"] += max(0, count-1)
        counts["all"] += sum(bool(e["notice"]) for e in row["events"]) - row["before"] + count
    return counts


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    for i, (name, source) in enumerate((("original", cases), ("variable", panel))):
        records = [score(case, START[i]) for case in source()]
        prior, new = (totals(records, key) for key in ("before", "after"))
        print(name, prior, new, flush=True)
        assert tuple(prior[k] for k in ("over", "tp", "fp", "false_notices", "repeats", "all", "d3")) == (
            (462, 421, 177, 321, 777, 8577, 393), (192, 184, 100, 209, 395, 3102, 166))[i]
        if len(sys.argv) > 1:
            with (Path(sys.argv[1]) / f"{name}.json").open("x") as f:
                json.dump(records, f, separators=(",", ":"))
