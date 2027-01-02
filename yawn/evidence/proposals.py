"""Opt-in offline CSV experiment. A proposal can name columns, never supply values."""
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
import json
import re

from .charges import Invalid
from .ordinary import review


# Canonical headings for ordinary.review and the complete permitted source labels.
_LABELS = {
    'invoice': ('Invoice ID', r'invoice (?:id|(?:serial )?number|code|identifier)'),
    'line': ('Line ID', r'line (?:id|number|reference|identifier)'),
    'service': ('Service', r'(?:(?:billed )?service|service billed|(?:service|line) description)'),
    'currency': ('Currency', r'(?:(?:billing|invoice) )?currency'),
    'account': ('Account ID', r'(?:billing )?account (?:id|number)'),
    'amount': ('Line charge', r'(?:(?:billed )?line (?:charge|amount)|line amount billed|charge for this line)'),
    'total': ('Invoice total', r'(?:invoice (?:grand )?total|total for this invoice)'),
    'due': ('Amount due', r'(?:amount (?:still )?due|balance due|unpaid invoice balance)'),
    'paid': ('Payment applied to this invoice', r'(?:payment applied to|paid on) this invoice'),
    'disputed': ('Disputed', r'(?:line )?disputed'),
}
_REQUIRED = {'invoice', 'line', 'service', 'currency', 'amount', 'total', 'due'}
# No free-form text, notes, expressions or qualifications in the service field.
_PRODUCT = re.compile(
    r'(?:voice|image|chat|audio|video|archive|code|search|studio|document|prompt|vector|'
    r'transcript|realtime|notebook|research) (?:parsing|completion|inference|storage|'
    r'synthesis|generation|cache|rendering|queries|seats|search|audio|review|workspace|indexing)|embeddings'
)


@dataclass(frozen=True)
class Finding:
    """Original coordinates only. Roles are in spreadsheet order, starting at A."""
    source: str
    headers: tuple[int, int]
    records: tuple[int, int]
    roles: tuple[str, ...]
    currency: str
    total: Decimal
    due: Decimal
    paid: Decimal | None
    dispute: str


@dataclass(frozen=True)
class Assessment:
    original: dict
    finding: Finding | None
    reason: str


class Rejected(ValueError):
    """Outside the experimental contract."""


def _require(condition, reason):
    if not condition:
        raise Rejected(reason)


def _unique(pairs):
    result = dict(pairs)
    _require(len(result) == len(pairs), 'duplicate JSON key')
    return result


def _decode(payload):
    _require(type(payload) is bytes and 0 < len(payload) <= 1024, 'proposal size or type')
    try:
        obj = json.loads(payload.decode('ascii'), object_pairs_hook=_unique)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise Rejected('invalid JSON') from None
    _require(type(obj) is dict and obj.keys() == {'version', 'source', 'headers', 'records', 'columns'},
             'proposal fields')
    _require(type(obj['version']) is int and obj['version'] == 1, 'version')
    for name in ('headers', 'records'):
        span = obj[name]
        _require(type(span) is list and len(span) == 2 and all(type(x) is int for x in span), 'coordinates')
    return obj


def _read(raw):
    _require(type(raw) is bytes and 0 < len(raw) <= 4096 and re.fullmatch(rb'[a-zA-Z0-9 ,.\n-]+\n', raw),
             'CSV subset')
    rows = [line.split(',') for line in raw.decode('ascii').splitlines()]
    width = len(rows[0])
    _require(2 <= len(rows) <= 42 and 1 <= width <= len(_LABELS), 'table size')
    _require(all(len(row) == width and all(row) for row in rows), 'incomplete table')
    return rows


def _columns(rows, depth):
    _require(depth in (1, 2) and 1 <= len(rows) - depth <= 40, 'header depth or record count')
    columns = {}
    for i, cells in enumerate(zip(*rows[:depth])):
        label = ' '.join(cells).lower()
        matches = [role for role, (_, pattern) in _LABELS.items() if re.fullmatch(pattern, label)]
        _require(len(matches) == 1, 'unknown or ambiguous label')
        columns[chr(65 + i)] = matches[0]
    _require(len(set(columns.values())) == len(columns) and _REQUIRED <= set(columns.values()),
             'missing or repeated role')
    return columns


def _search(rows, digest):
    alternatives = []
    for depth in (1, 2):
        try:
            columns = _columns(rows, depth)
        except Rejected:
            continue
        alternatives.append(dict(version=1, source=digest, headers=[1, depth],
                                 records=[depth + 1, len(rows)], columns=columns))
    _require(len(alternatives) == 1, 'no unique layout')
    return alternatives[0]


def _records(rows, digest, proposal):
    _require(proposal['source'] == digest, 'source mismatch')
    depth = proposal['headers'][1]
    _require(proposal['headers'][0] == 1 and proposal['records'] == [depth + 1, len(rows)], 'table coverage')
    columns = _columns(rows, depth)
    _require(proposal['columns'] == columns, 'unsupported column assignment')
    roles = tuple(columns.values())
    items = [dict(zip(roles, row)) for row in rows[depth:]]
    first = items[0]
    for role in first.keys() - {'line', 'amount', 'service', 'disputed'}:
        _require(all(row[role] == first[role] for row in items), 'inconsistent scope or control')
    _require(first['currency'] in ('EUR', 'USD', 'GBP'), 'currency')
    _require(len({row['line'] for row in items}) == len(items), 'duplicate line')
    _require('paid' not in first or 'account' in first, 'missing payment scope')
    for row in items:
        for role in row.keys() & {'invoice', 'line', 'account'}:
            _require(re.fullmatch('[A-Z]{1,6}-?[0-9]{1,9}', row[role]), 'identifier')
        _require(_PRODUCT.fullmatch(row['service'].lower()), 'service')
        _require(row.get('disputed') in (None, 'yes', 'no'), 'dispute status')
        for role in row.keys() & {'amount', 'total', 'due', 'paid'}:
            _require(re.fullmatch(r'(?:0|[1-9][0-9]{0,7})\.[0-9]{2}', row[role]), 'money format')
            _require(role == 'due' or row[role] != '0.00', 'nonpositive charge or payment')

    return depth, roles, items


def _verify(raw, digest, depth, roles, items):
    first = items[0]
    # Replace headings only. Leave all financial arithmetic to the ordinary reader.
    header = ','.join(_LABELS[role][0] for role in roles).encode('ascii')
    view = review([header + b'\n' + raw.split(b'\n', depth)[-1]])[0]
    trust = view['trust']
    normalized = view.get('normalized', {})
    dispute = ('not_disclosed' if 'disputed' not in first else
               'disputed' if any(row['disputed'] == 'yes' for row in items) else 'undisputed')
    payment = normalized.get('payment')
    paid = Decimal(payment) if payment is not None else None
    expected_paid = Decimal(first['paid']) if 'paid' in first else None
    _require(trust['state'] == 'verified' and trust['checkedCharges'] and trust['checkedBalance']
             and not trust['paymentAuthorized'] and trust['dispute'] == dispute
             and normalized.get('charges') == len(items) and view['currency'] == first['currency']
             and Decimal(view['total']) == Decimal(first['total']) and Decimal(view['due']) == Decimal(first['due'])
             and trust['facts']['payments'] == ('checked' if 'paid' in first else 'unknown')
             and paid == expected_paid,
             'ordinary review did not confirm every fact')
    return Finding(digest, (1, depth), (depth + 1, depth + len(items)), roles, view['currency'],
                   Decimal(view['total']), Decimal(view['due']), paid, dispute)


def _assess(raw, propose):
    rows = _read(raw)
    original = review([raw])[0]
    digest = sha256(raw).hexdigest()
    try:
        trust = original['trust']
        _require(trust['state'] in ('insufficient', 'unsupported') and trust['dispute'] == 'unknown'
                 and not original.get('warnings') and not original.get('assertions')
                 and not trust['paymentAuthorized'] and not trust['checkedCharges'] and not trust['checkedBalance']
                 and not {'total', 'due', 'printedDue', 'normalized', 'currency'} & original.keys(),
                 'preserve existing review')
        layout = _records(rows, digest, propose(rows, digest))
        finding = _verify(raw, digest, *layout)
    except (Rejected, Invalid) as exc:
        return Assessment(original, None, str(exc))
    return Assessment(original, finding, 'confirmed by ordinary review')


def assess(raw: bytes, proposal: bytes) -> Assessment:
    """Test a single untrusted JSON proposal. Never fall back to enumeration."""
    return _assess(raw, lambda rows, digest: _decode(proposal))


def search(raw: bytes) -> Assessment:
    """Control arm. Try both header depths without any agent input."""
    return _assess(raw, _search)
