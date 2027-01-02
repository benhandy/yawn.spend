"""Offline sensitivity test. The alert engine receives the original billing data only."""
from collections import Counter
from datetime import timedelta
from fractions import Fraction
from itertools import accumulate

from enterprise import watch_math, watch_priority, workload
from .panel import START, DAY, FUTURES, SCOPE, cycle


def snapshot(events, charges, now):
    """Pass received data only. Use closed UTC days, never fill gaps."""
    available = [x for x in events if x.received <= now and x.job == 'J' and x.scope == SCOPE]
    booked = [x for x in charges if x.posted <= now and x.scope == SCOPE and x.day.date() < now.date()]
    assert len({x.ref for x in booked}) == len(booked)
    rows = []
    for i in range((now.date()-START.date()).days):
        d = START + i*DAY
        values = [x.amount for x in booked if x.day == d]
        assert values, 'missing ordinary day'
        rows.append([str(d.date()), str(sum(values))])
    ordered = sorted(available)
    if [x.kind for x in ordered] != ['start', 'complete']:
        return rows, None
    a, b = ordered
    lines = [x for x in booked if x.job == 'J']
    if (len(lines) != 1 or not lines[0].ref or not a.run or a.run != b.run or lines[0].run != a.run
            or not lines[0].day <= a.at < b.at < lines[0].day + DAY
            or any(x.received < x.at for x in ordered)):
        return rows, None
    line = lines[0]
    day = str(line.day.date())
    return rows, dict(day=day, amount=str(line.amount), recorded=dict(rows)[day],
                      status='finished', basis='record', as_of=str(max(a.received, b.received, line.posted).date()), next='')


def trace(policy, events, charges):
    old = dict(policy={}, result={}, rows=[], active=False, peak=0, acknowledged=False)
    revised = False
    for i in range(3, 28):
        now = START + i*DAY + timedelta(hours=6)
        rows, item = snapshot(events, charges, now)
        corrected = rows[:len(old['rows'])] != old['rows']
        revised |= corrected
        result = watch_math.evaluate(policy, rows, now.date())
        state = watch_priority.transition(old, policy, result, corrected)
        old = dict(state, result=result, policy=policy, rows=rows)
        alternative = workload.scenario(dict(policy, workload=item), rows, result, now.date()) if item and not revised else {}
        yield i, sum(int(v) for _, v in rows), corrected, result, state, alternative


def score(group, future):
    policy, events, charges = cycle(group, future)
    seen = list(trace(policy, events, charges))
    # The oracle uses the synthetic invoice only after the trajectory is frozen.
    limit = int(policy['limit'])
    final = [sum(x.amount for x in charges if x.day == START+k*DAY) for k in range(28)]
    breach = next((n for n, v in enumerate(accumulate(final)) if v > limit), None)
    label = 'true' if breach is not None else 'false'
    stats = Counter(cycles=1, overruns=int(breach is not None))
    warnings = []
    for i, known, corrected, result, state, alt in seen:
        stats['checks'] += 1
        stats['corrections'] += corrected
        stats['all_local_notices'] += bool(state['notice'])
        active = result['status'] in ('projected', 'threshold')
        stats['projected_notices'] += bool(state['notice'] and result['status'] == 'projected')
        if (breach is not None and i > breach) or known > limit:
            continue
        if result.get('outlook_exact'):
            stats['eligible'] += 1
            stats['comparisons'] += bool(alt)
            facts = Fraction(result['outlook_exact'])
            stats['primary_'+label] += facts > limit
            stats['conditional_'+label] += Fraction(alt.get('exact', facts)) > limit
        if active and state['notice']:
            warnings.append(i)
            if len(warnings) == 1:
                veto = (bool(alt) and Fraction(alt['exact']) <= limit
                        and result['status'] == 'projected' and not corrected
                        and not any(result.get(k) for k in ('urgent', 'reached', 'response_due')))
    if warnings:
        stats['warned_'+label] += 1
        stats['notices_'+label] += len(warnings)
        stats['repeats'] += len(warnings)-1
        if breach is not None:
            stats['lead_3'] += breach-warnings[0] >= 3
        if veto:
            stats['held_'+label] += 1
            if breach is not None:
                stats['delayed' if len(warnings) > 1 else 'lost'] += 1
            elif len(warnings) == 1:
                stats['avoided_false_cycles'] += 1
    return stats


if __name__ == '__main__':
    total = Counter()
    for future in FUTURES:
        part = sum((score(g, future) for g in range(24)), Counter())
        total.update(part)
        print(future, dict(part))
    print('all', dict(sorted(total.items())))
