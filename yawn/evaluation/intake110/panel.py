"""Fictional file generator and exact answers. Standard library only."""
import csv
from datetime import date, timedelta
from io import StringIO
from itertools import permutations
from typing import NamedTuple


class Case(NamedTuple):
    id: str
    kind: str
    raw: bytes
    policy: dict | None
    expected: list | dict | None
    reason: str


def encode(headings, rows, order=(0, 1, 2, 3), sep=',', quoted=False, bom=False):
    out = StringIO(newline='')
    writer = csv.writer(out, delimiter=sep, lineterminator='\r\n' if quoted else '\n',
                        quoting=csv.QUOTE_ALL if quoted else csv.QUOTE_MINIMAL)
    for row in [headings, *rows]:
        writer.writerow([row[i] for i in order])
    return out.getvalue().encode('utf-8-sig' if bom else 'utf-8')


CANON = ('date', 'scope', 'unit', 'amount')
ALIAS = [
    ('Usage Date', 'Account ID', 'Currency', 'Cost'),
    ('DAY', 'PROJECT', 'UNIT', 'USAGE'),
    ('billing date', 'account', 'currency', 'spend'),
    ('Date', 'Account', 'Unit', 'Daily Total'),
    ('usage_date', 'account_id', 'currency', 'daily_total'),
]


def daily(blind):
    account = '0000702' if blind else 'Fern / Production-8'
    start = date(2023, 12, 31) if blind else date(2024, 2, 28)
    days = [str(start + timedelta(days=i)) for i in range(367)]

    def policy(unit):
        return dict(scope=account, kind=unit, start=days[0], end=days[365])

    pairs = {
        'USD': [('0.00', '0'), ('19.50', '19.5'), ('999999999999.99', '999999999999.99')],
        'credits': [('0.000001', '0.000001'), ('837.510000', '837.51'), ('4', '4')],
    }
    if blind:
        pairs = {
            'USD': [('17', '17'), ('0.01', '0.01'), ('400.00', '400')],
            'credits': [('71.000008', '71.000008'), ('0', '0'), ('999999999999.999999', '999999999999.999999')],
        }

    for i, order in enumerate(permutations(range(4))):
        if blind != (i % 4 == 3):
            continue
        labels = ALIAS[i % len(ALIAS)] if i else CANON
        for unit, values in pairs.items():
            rows = [(d, account, unit, raw) for d, (raw, _) in zip(days, values)]
            answer = [[d, result] for d, (_, result) in zip(days, values)]
            raw = encode(labels, rows, order, ',;\t'[i % 3], i % 2, i % 5 == 1)
            yield Case(f'layout-{i}-{unit}', 'daily', raw, policy(unit), answer, 'daily export')

    count = 1 if blind else 366
    rows = [(d, account, 'USD', '0.10') for d in days[:count]]
    yield Case(f'span-{count}', 'daily', encode(CANON, rows), policy('USD'),
               [[d, '0.1'] for d in days[:count]], 'inclusive day limit')

    unit = 'credits' if blind else 'USD'
    header = ALIAS[1] if blind else CANON
    sep = ';' if blind else ','
    base = [(d, account, unit, '4') for d in days[:3]]

    def hold(name, raw):
        return Case(name, 'daily', raw, policy(unit), None, name.replace('-', ' '))

    def invalid(name, rows):
        return hold(name, encode(header, rows, sep=sep))

    yield invalid('no-data', [])
    yield invalid('repeated-day', [base[0], *base])
    yield invalid('missing-first', base[1:])
    yield invalid('gap', base[::2])
    yield invalid('reverse', base[::-1])
    yield invalid('too-many', [(d, account, unit, '0') for d in days])
    yield hold('bad-encoding', encode(header, base, sep=sep) + b'\xff')
    yield hold('over-size', encode(header, base, sep=sep) + b'x' * 65536)
    yield hold('broken-quote', encode(header, base, sep=sep) + b'"')
    yield hold('short-record', encode(header, base, sep=sep) + b'4\n')
    yield hold('summary-line', encode(header, base, sep=sep) + sep.join(('', 'Total', unit, '12')).encode())
    yield hold('headerless', encode(base[0], base[1:], sep=sep))

    wrong = [
        ('another-account', 1, account + '0'), ('mixed-units', 2, 'USD' if blind else 'credits'),
        ('missing-date', 0, ''), ('wrong-date', 0, '2024-02-30'),
        ('precision', 3, '0.1234567' if blind else '0.005'), ('magnitude', 3, '1000000000000'),
        ('negative', 3, '-12'), ('blank', 3, ''), ('exponent', 3, '3E4'),
        ('formula', 3, '=3+2'), ('symbol', 3, '$4'), ('locale', 3, '1,50'),
    ]
    if blind:
        wrong.extend([('scope-space', 1, ' ' + account), ('grouping', 3, '1 200'),
                      ('timestamp', 0, days[1] + 'T00:00Z'), ('trailing-space', 3, '4 ')])
    for name, index, replacement in wrong:
        rows = [list(row) for row in base]
        rows[1][index] = replacement
        yield invalid(name, rows)

    decoys = [(0, 'Invoice Date'), (1, 'Billing Contact'), (2, 'Exchange Rate'),
              (3, 'Cost per Unit'), (3, 'Cumulative Spend'), (3, 'Usage Tokens'),
              (3, 'Amount Due'), (3, 'Amount (cents)'), (3, 'Payment'), (3, 'Refund')]
    if blind:
        decoys = [(0, 'Posting Date'), (1, 'Account Owner'), (2, 'Unit Price'),
                  (3, 'Daily Total Tax'), (3, 'Estimated Cost'), (3, 'Usage Limit'),
                  (3, 'Spend YTD'), (3, 'Amount EUR'), (3, 'Usage\nCost')]
    for i, (index, heading) in enumerate(decoys):
        labels = list(header)
        labels[index] = heading
        yield hold(f'misleading-{i}', encode(labels, base, sep=sep))

    extras = ['usage date', 'Account', 'Budget', 'cost', 'unit', 'Model', 'Project ID']
    for i, extra in enumerate(extras):
        rows = [(*row, '4') for row in base]
        yield hold(f'extra-{i}', encode((*header, extra), rows, range(5), sep))
    yield hold('alias-collision', encode(('Date', 'Account', 'Cost', 'Spend'), base, sep=sep))
    yield hold('provider-projection', encode(('Date', 'Provider', 'Currency', 'Cost'), base))
    yield hold('native-detail', encode(
        ('UsageStartTime', 'BillingAccountId', 'Service', 'Currency', 'BilledCost'),
        [('2024-01-01T09:00Z', account, 'Elm', 'USD', '3.11')], range(5)))


def bills(blind):
    unit = 'EUR' if blind else 'USD'
    days = ('2023-08-31', '2023-09-01') if blind else ('2024-02-29', '2024-03-01')
    labels = ('service_date', 'Vendor', 'Charge', 'Currency Code') if blind else (
        'Charge Date', 'Provider Name', 'Cost', 'Currency')
    order = (3, 1, 2, 0) if blind else (2, 0, 3, 1)
    lines = [(days[0], 'Crane', '17.29', unit), (days[0], 'Rowan', '9.01', unit),
             (days[1], 'Crane', '0.000007', unit)]
    control = ('', 'Total', '26.300007', unit)
    expected = dict(start=days[0], end=days[1], currency=unit, total='26.300007',
                    format='CSV', rows=[
                        dict(number=2, date=days[0], provider='Crane', amount='17.29'),
                        dict(number=3, date=days[0], provider='Rowan', amount='9.01'),
                        dict(number=4, date=days[1], provider='Crane', amount='0.000007')])

    def bill(name, rows, answer=None):
        return Case('bill-' + name, 'bill', encode(labels, rows, order, quoted=True, bom=blind),
                    None, answer, name.replace('-', ' '))

    yield bill('unchecked', lines, dict(expected, checked=False, control=None))
    yield bill('checked', [*lines, control], dict(expected, checked=True, control=5))
    yield bill('subcent-conflict', [*lines, ('', 'Total', '26.30', unit)])
    yield bill('duplicate', [*lines, (days[0], 'Crane', '17.290', unit)])
    yield bill('mixed', [*lines, (days[1], 'Rowan', '9', 'JPY')])
    yield bill('gap', [*lines, ('2024-03-04', 'Rowan', '9', unit)])
    for role in (('Credit Memo', 'Opening Balance', 'Tax') if blind else
                 ('Payment Received', 'Grand Total', 'Refund')):
        yield bill(role.replace(' ', '-'), [*lines, (days[1], role, '17.29', unit)])


def cases(split='main'):
    if split not in ('main', 'holdout'):
        raise ValueError('Unknown split')
    for case in (*daily(split == 'holdout'), *bills(split == 'holdout')):
        yield case._replace(id=f'{split}-{case.id}')
