"""Fabricate two independent UTC streams. No imports from the forecasting code."""
from datetime import datetime, timedelta, timezone
from typing import NamedTuple


START = datetime(2026, 5, 1, tzinfo=timezone.utc)
DAY = timedelta(days=1)
FUTURES = ('finished', 'retry', 'restart', 'recurring', 'cancelled',
           'concurrent', 'late', 'rate', 'shared')
SCOPE = ('Account A', 'compute', 'USD')


class Event(NamedTuple):
    at: datetime
    received: datetime
    kind: str
    run: str = 'r1'
    job: str = 'J'
    scope: tuple = SCOPE


class Charge(NamedTuple):
    ref: str
    day: datetime
    posted: datetime
    amount: int
    run: str = 'r1'
    job: str = 'J'
    scope: tuple = SCOPE


def cycle(group, future):
    ordinary = 200 * (1 + group // 12)
    job = ordinary * (6 + group % 4)
    limit = ordinary * 28 + job + ordinary // 2
    policy = dict(start=str(START.date()), end=str((START+27*DAY).date()), kind='USD',
                  scope='Account A / compute', limit=str(limit), threshold=90+group % 2*5,
                  freshness=0, paused=False, rate='')
    day = START + (10 + group % 3)*DAY
    more = day + 4*DAY
    lag = timedelta(hours=(2, 18, 58)[group // 4 % 3])
    events, charges = [], []

    def event(t, kind, delay, run='r1', name='J'):
        events.append(Event(t, t+delay, kind, run, name))

    event(day + DAY/4, 'start', DAY/24)
    event(day + DAY/2, 'complete', lag)
    charges.append(Charge('line', day, day+DAY, job, job='shared' if future=='shared' else 'J'))
    if future in ('recurring', 'cancelled'):
        event(day + DAY/2, 'scheduled', DAY/12, 'r2')
    if future == 'cancelled':
        event(more-DAY/2, 'cancelled', DAY/8, 'r2')
    if future in ('retry', 'restart', 'recurring', 'concurrent'):
        name = 'K' if future == 'concurrent' else 'J'
        event(day+DAY/3 if name == 'K' else more, 'start', lag, 'r2', name)
        partial = future == 'retry'
        event(more+DAY/4, 'partial' if partial else 'complete', lag, 'r2', name)
        charges.append(Charge('second', more, more+2*DAY, job//3 if partial else job, 'r2', name))
    if future == 'late':
        charges.append(Charge('late', day, more+DAY, ordinary))
    # Ordinary daily postings are complete at midnight and can be corrected later.
    for n in range(28):
        stamp = START + n*DAY
        price = ordinary * (2 if future == 'rate' and stamp >= more else 1)
        charges.append(Charge(str(n), stamp, stamp+DAY, price, '', ''))
    return policy, events, charges
