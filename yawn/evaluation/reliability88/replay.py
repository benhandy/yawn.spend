"""Daily UTC simulation. Give the production rules only the latest published prefix."""
from collections import Counter
from datetime import date, timedelta

from enterprise.watch_math import evaluate
from enterprise.watch_priority import transition
from .panel import FAMILIES, cases, crossing

START = date(2028, 2, 14)
MODES = ("clean", "delayed", "corrected", "combined")


def streams():
    panel = list(cases())
    validate(panel)
    yield from panel
    for r in panel:
        if r["mode"] in ("clean", "corrected"):
            mode = "outages" if r["mode"] == "clean" else "outages_corrected"
            yield dict(r, mode=mode, releases=[(d, values) for d, values in r["releases"]
                                              if d not in (5, 13, 14, 23, 24, 25, 26)])


def usd(cents):
    return f"{cents // 100}.{cents % 100:02}"


def terms(limit, lead):
    return dict(scope="Synthetic", kind="USD", limit=usd(limit), threshold=95,
                lead_days=lead, freshness=0, interval=1440, rate="", paused=False,
                synthetic=False, start=str(START), end=str(START + timedelta(days=29)))


def schedule(releases):
    """Day zero sets the policy. No polling after close unless an amendment arrives."""
    visible = []
    deliveries = dict(releases)
    for day in range(39):
        if len(visible) == 30 and day not in deliveries:
            continue
        visible = deliveries.get(day, visible)
        rows = [[str(START + timedelta(days=i)), usd(value)] for i, value in enumerate(visible)]
        yield day, rows, day in deliveries


def simulate(policy, releases, rule=transition):
    old = dict(result={}, policy={}, active=False, acknowledged=False, peak=0, rows=[])
    for day, rows, delivered in schedule(releases):
        result = evaluate(policy, rows, START + timedelta(days=day))
        status = result["status"]
        if 0 < len(rows) < min(day, 30):
            assert status == "stale" and not result["projected"] and not result["outlook"]
        if len(rows) == 30:
            assert status == "closed"
        corrected = delivered and rows[:len(old["rows"])] != old["rows"]
        # watch._check persists only material changes. A reread must never
        # count yesterday's outbox item again.
        notice = ""
        if (policy, rows, result) != (old["policy"], old["rows"], old["result"]):
            state = rule(old, policy, result, corrected)
            notice = state["notice"]
            if corrected:
                assert notice.startswith("Corrected evidence")
            old = dict(state, policy=policy, rows=rows, result=result)
        yield day, status, notice, corrected


def validate(panel):
    assert len(panel) == 640
    assert Counter(r["family"] for r in panel) == {family: 80 for family in FAMILIES}
    clean = {r["id"]: r for r in panel if r["mode"] == "clean"}
    assert len({tuple(r["truth"]) for r in clean.values()}) == len(clean) == 160
    assert {(r["id"], r["mode"]) for r in panel} == {(key, m) for key in clean for m in MODES}
    for r in panel:
        base = clean[r["id"]]
        assert all(base[key] == r[key] for key in ("truth", "limit", "family"))
        assert len(r["truth"]) == 30 and type(r["limit"]) is int and r["limit"] > 0
        previous, last = [], 0
        for day, values in r["releases"]:
            assert last < day <= 38 and len(previous) <= len(values) <= min(day, 30)
            assert values and all(type(v) is int and v >= 0 for v in values)
            if r["mode"] in ("clean", "delayed"):
                assert values == r["truth"][:len(values)]
            if r["mode"] in ("clean", "corrected"):
                assert day == last + 1 or last >= 30
                assert len(values) == min(day, 30)
            previous, last = values, day
        assert previous == r["truth"]


def breach(values, limit):
    day = crossing(values, limit)
    assert day == next((i for i in range(len(values)) if sum(values[:i+1]) > limit), None)
    return day


def score(crossed, notices):
    if crossed is None:
        return "investigate" if notices else "quiet"
    if not notices:
        return "absent"
    days = crossed - notices[0]
    if days >= 3:
        return "advance"
    if days > 0:
        return "short"
    return "same" if days == 0 else "late"


def measure(record, lead, rule=transition, *, plans=None):
    policy = terms(record["limit"], lead)
    if plans:
        policy["plans"] = plans
    events = list(simulate(policy, record["releases"], rule))
    # Scoring data becomes available only after every issuance has been frozen.
    first = next(values for _, values in record["releases"] if len(values) == 30)
    initial = breach(first, record["limit"])
    final = breach(record["truth"], record["limit"])
    notices = [(d, status) for d, status, message, _ in events if message]
    projections = [day for day, status in notices if status == "projected"]
    assert all(d < 30 for d in projections)
    # A projection can accompany a correction even if it would otherwise
    # have been silent. Show a stricter sensitivity without changing policy.
    ordinary = [d for d, status, message, corrected in events
                if message and status == "projected" and not corrected]
    eligible = next((d for d, status, _, _ in events
                     if d >= 3 and status in ("watch", "projected", "threshold")), None)
    return dict(id=record["id"], family=record["family"], mode=record["mode"], lead=lead,
                first_eligible=eligible, excluding_corrections=score(final, ordinary),
                original=initial, final=final, projections=projections, notices=notices,
                corrections=[d for d, _, _, changed in events if changed],
                stale=sum(status == "stale" for _, status, _, _ in events),
                before=score(initial, projections), after=score(final, projections))


def summarize(rows):
    clean = {r["id"]: r for r in rows if r["mode"] == "clean"}
    results = {}
    for mode in (*MODES, "outages", "outages_corrected"):
        group = [r for r in rows if r["mode"] == mode]
        totals = Counter({key: 0 for key in ("advance", "short", "same", "late", "absent", "investigate", "quiet")})
        for r in group:
            totals[r["after"]] += 1
            prior = clean[r["id"]]["after"] == "advance"
            early = r["after"] == "advance"
            totals["lost"] += prior and not early
            totals["gained"] += early and not prior
            totals["seven"] += int(early and r["final"] - r["projections"][0] >= 7)
            totals["strict_advance"] += r["excluding_corrections"] == "advance"
            totals["no_chance"] += (r["final"] is not None and
                                    (r["first_eligible"] is None or r["final"] - r["first_eligible"] < 3))
            totals["repeats"] += max(0, len(r["projections"]) - 1)
            totals["notices"] += len(r["notices"])
            totals["evidence"] += sum(s in ("stale", "missing") for _, s in r["notices"])
            totals["corrections"] += len(r["corrections"])
            totals["stale_days"] += r["stale"]
            totals["flip"] += (r["original"] is None) != (r["final"] is None)
            totals["shift"] += (r["original"] is not None and r["final"] is not None
                                and r["original"] != r["final"])
            totals["rescored"] += r["before"] != r["after"]
        results[mode] = dict(totals)
    return results
