"""One item schedule and a separately asserted subtotal of its service charges.

A sparse control column is an invoice assertion, never a source of individual
payments. Only the shared settlement reader interprets the amounts.
"""
from functools import lru_cache
import re

from . import classified, classified_records, meanings, remittance, tables
from .charges import Invalid, SUPPORTED, letter, require
from .normalize import Cell, Ledger, RATES, SCOPE, TABS, UNIT, _dimension
from .settlement import Mismatch

_SUBTOTAL = {'chargessubtotal', 'chargesubtotal', 'servicechargessubtotal',
             'servicessubtotal', 'servicesubtotal', 'subtotalofcharges'}
_NAMES = {
    **dict.fromkeys(_SUBTOTAL, 'charges_subtotal'),
    **dict.fromkeys(('tax', 'taxamount', 'salestax', 'totaltax'), 'tax'),
    **dict.fromkeys(('creditapplied', 'creditsapplied', 'appliedcredit', 'appliedcredits',
                    'creditappliedtothisinvoice', 'creditsappliedtothisinvoice'), 'credit_amount'),
    **dict.fromkeys(('paymentreceived', 'paymentsreceived', 'paymentapplied',
                    'paymentsapplied', 'amountpaid', 'paidamount'), 'invoice_paid'),
    'invoicedisputestatus': 'status',
    'workload': 'service',
    # A closing balance can include previous invoices or other activity.
    'closingbalance': '',
}
_CONTROLS = {'charges_subtotal', 'tax', 'credit_amount', 'invoice_paid', 'due', 'status'}
_ITEM = {'provider', 'service', 'amount', 'line_id', 'team', 'project', 'department', 'start', 'end', 'period'}
_ITEM |= UNIT.keys() | RATES
_LAYOUT = 'Use one item table with a labeled charges subtotal and clearly identified invoice controls.'
_OWNER = 'Include one invoice number and currency. Keep each customer and supplier separate.'
_MISSING = 'Supply the missing field or request a complete copy of this invoice.'


def _names(labels):
    return tuple(_NAMES.get(meanings._name(label), role)
                 for label, role in zip(labels, meanings.roles(labels)))


def _services(names):
    return 'service' in names and ('amount' in names or any(
        name in names and rate in names for name, (rate, _) in UNIT.items()))


def _candidate(rows):
    # Bound speculation even for a large unrelated register. Other readers
    # own printed final totals and classified quantity schedules.
    found = set()
    for _, cells in rows[:24] + rows[max(24, len(rows)-24):]:
        names = _names(cells)
        if 'total' in names or ('service' in names and classified.candidate(cells)):
            return False
        found.update(names)
    return 'charges_subtotal' in found and _services(found)


class _Book:
    def __init__(self):
        self.ledger = Ledger()
        self.dimension = lru_cache(maxsize=128)(_dimension)
        self.seen = set()
        self.summary = set()
        self.ids = set()

    def record(self, row, *, item=False):
        if item:
            require(_services(row) and row.keys() <= SCOPE | _CONTROLS | _ITEM, _LAYOUT)
            require(not self.summary & row.keys() & _CONTROLS, _LAYOUT)
            if 'line_id' in row:
                identity = row['line_id'].text.casefold()
                require(identity not in self.ids, 'Check the repeated line number.')
                self.ids.add(identity)
            self.ledger.lines.append({k: v for k, v in row.items() if k in _ITEM})
        else:
            require(row.keys() <= SCOPE | _CONTROLS and not self.summary & row.keys()
                    and not self.seen & row.keys() & _CONTROLS, _LAYOUT)
            self.summary.update(row)
        self.seen.update(row)
        if 'status' in row:
            cell = row['status']
            status = ' '.join(cell.text.lower().split())
            require(status in {'disputed', 'undisputed', 'not disclosed'},
                    'Check the invoice dispute status with the issuer.')
            previous = self.ledger.invoice_status
            if previous and previous.text != status:
                raise Mismatch('dispute', 'The invoice dispute statuses disagree.')
            if not previous:
                self.ledger.invoice_status = Cell(status, cell.source, cell.heading)
        self.ledger.record(row, self.dimension)

    def finish(self):
        ledger = self.ledger
        require(ledger.lines and 'charges_subtotal' in self.seen, _LAYOUT)
        require({'invoice', 'currency'} <= ledger.scope.keys()
                and ledger.scope['currency'].text in SUPPORTED, _OWNER)
        category = lru_cache(maxsize=128)(meanings.category)
        for i, row in enumerate(ledger.lines):
            if not i % 128:
                tables.checkpoint()
            require(category(row['service'].text, ledger.scope['currency'].text, service_schedule=True) == 'charge',
                    'Keep adjustments and payment information separate from service charges.')
        return ledger


def _columns(labels, *, separate_issuer=False):
    names = _names(labels)
    if separate_issuer:
        names = tuple('provider' if meanings._name(label) == 'provider' else name
                      for label,name in zip(labels,names))
    require(all(names) and len(set(names)) == len(names), _LAYOUT)
    return [(name, meanings._name(label)) for name, label in zip(names, labels)]


def _items(book, labels, rows, location, *, child=False):
    # Only an independent invoice header can make a provider a line
    # attribute. A second issuer column remains subject to identity checks.
    issuer = book.ledger.scope.get('issuer')
    independent = ({'issuer','invoice','currency'} <= book.summary and issuer
                   and issuer.heading in {'supplier','issuer','invoiceissuer','issuedby','billedby'})
    columns = _columns(labels, separate_issuer=independent)
    schema = {name for name, _ in columns}
    require(schema <= _ITEM | SCOPE | _CONTROLS and not schema & book.summary & _CONTROLS, _LAYOUT)
    if child:
        require(not schema & _CONTROLS and schema & SCOPE <= book.summary, _OWNER)
    for i, (number, cells) in enumerate(rows):
        if not i % 128:
            tables.checkpoint()
        require(not any(v.strip() for v in cells[len(columns):]), _LAYOUT)
        row = {}
        for j, (name, heading) in enumerate(columns):
            value = cells[j].strip() if j < len(cells) else ''
            if not value:
                require(name in _CONTROLS, _MISSING)
                continue
            row[name] = Cell(value, location(number, j), heading)
        book.record(row, item=True)
    require(schema <= book.seen, _MISSING)


def _matrix(rows, location):
    book = _Book()
    header = None
    needs_receipt = False
    i = 0
    while i < len(rows):
        number, cells = rows[i]
        positions = [j for j, c in enumerate(cells) if c.strip()]
        labels = [cells[j] for j in positions]
        names = _names(labels)
        if (len(labels) == 2 and meanings._name(labels[0]) == 'paymentappliedtothisinvoice'
                and re.fullmatch(r'yes\s*[-–—,]\s*(?:receipt details?|payment register|receipts?) '
                                 r'required(?: for (?:the )?amount)?', labels[1].strip(), re.I)):
            require(not needs_receipt and 'invoice' in book.summary and header is None, _LAYOUT)
            needs_receipt = True
            i += 1
            continue
        if remittance.starts_batch(cells):
            require(header is None, _LAYOUT)
            i = remittance.batch(book.ledger, rows, i, location)
            require(i < len(rows) and _services(_names(rows[i][1])), _LAYOUT)
            continue
        if remittance.starts_register(cells):
            remittance.receipts(book.ledger, rows, i, location, book.dimension)
            break
        i += 1
        if len(labels) == 1 and meanings._name(labels[0]) in {'servicedetail', 'servicedetails'}:
            require(header is None and i < len(rows)
                    and _services(_names(rows[i][1])), _LAYOUT)
            continue
        if _services(set(names)):
            require(header is None, _LAYOUT)
            header = cells[:positions[-1]+1]
            if book.ledger.register and book.ledger.register.batch:
                require(not set(names) & (SCOPE | _CONTROLS), 'Check the detached service schedule.')
            start = i
            # A vertical subtotal or a complete horizontal summary opens
            # the footer. Never treat a lone tax or credit line as a footer.
            while i < len(rows):
                if not i % 128:
                    tables.checkpoint()
                fields = rows[i][1]
                if (remittance.starts_register(fields) or
                        any('sub' in v.lower() and meanings._name(v) in _SUBTOTAL for v in fields)):
                    break
                i += 1
            require(i > start, _LAYOUT)
            _items(book, header, rows[start:i], location)
            continue
        vertical_status = (len(names) == 2 and names[0] == 'status'
                           and labels[1].lower() in {'disputed','undisputed','not disclosed'})
        if len(names) >= 2 and all(names) and not vertical_status:
            require(i < len(rows), _MISSING)
            number, values = rows[i]
            i += 1
            require([j for j, v in enumerate(values) if v.strip()] == positions, _LAYOUT)
            columns = _columns(labels)
        else:
            require(labels and len(labels) % 2 == 0, _LAYOUT)
            columns = _columns(labels[::2])
            positions = positions[1::2]
            values = cells
        book.record({name: Cell(values[j].strip(), location(number, j), heading)
                     for (name, heading), j in zip(columns, positions)})
    if needs_receipt:
        require(book.ledger.receipts, 'This bill requires a receipt that names the invoice.')
    return book.finish()


def _json_items(book, rows, records, source=''):
    # The decoder builds union columns. Keep field positions from the
    # original object even when keys arrive late or in different orders.
    labels = rows[0][1]
    objects = dict(records)

    @lru_cache(maxsize=1)
    def positions(n):
        return {key: i for i, key in enumerate(objects[n], 1)}

    def location(n, j):
        prefix = f'{source} · entry {n-1}' if source else f'Record {n-1}'
        return f'{prefix} · field {positions(n)[labels[j]]}'

    _items(book, labels, rows[1:], location, child=bool(source))


def _parallel(book, children, budget):
    # Two arrays specify an ordered pair per index. No broadcasting, padding
    # or truncation, and no implicit join to additional parallel schedules.
    columns = {}
    for label, values, source in children:
        tables._validate(label)
        role = meanings._name(label)
        require(role in {'service', 'amount'} and role not in columns and values, _LAYOUT)
        columns[role] = values, source
    require(len(columns['service'][0]) == len(columns['amount'][0]), _LAYOUT)
    for i in range(len(columns['service'][0])):
        if not i % 128:
            tables.checkpoint()
        row = {}
        for role, (values, source) in columns.items():
            value = values[i]
            require(isinstance(value, str) and value.strip(), _MISSING)
            row[role] = Cell(value.strip(), f'{source} · entry {i+1}', role)
        budget.add([], i+1, [values[i] for values, _ in columns.values()])
        book.record(row, item=True)


def _structured(raw):
    if not re.search(rb'(?:(?:service[ _-]?)?charges?|services?)[ _-]?sub[ _-]?total|'
                     rb'sub[ _-]?total[ _-]?of[ _-]?charges', raw, re.I):
        return None
    tables._check(len(raw) <= tables.MAX_BYTES, tables.SIZE)
    try:
        records = list(tables._records(tables._decode(raw), depth=6))
    except Invalid:
        raise
    except (ValueError, RecursionError):
        raise Invalid(tables.FLAT) from None
    if not records or not all(isinstance(r, dict) for _, r in records):
        return None
    budget = tables._Budget()
    if not any(isinstance(v, (dict, list)) for _, r in records for v in r.values()):
        rows = tables._json_rows(records, budget)
        if not _candidate(rows):
            return None
        labels = rows[0][1]
        if all(name == f'column{i}' for i, name in enumerate(labels, 1)):
            return _matrix(rows[1:], lambda n, j: f'Record {n-1} · column {j+1}')
        book = _Book()
        _json_items(book, rows, records)
        return book.finish()

    if len(records) != 1 or classified_records._candidate(records[0][1]):
        return None
    number, parent = records[0]
    path = f'Record {number-1}'
    if set(parent) == {'invoice'} and isinstance(parent['invoice'], dict):
        parent, path = parent['invoice'], path + ' · field 1'
    groups, children = [], []
    for i, (label, value) in enumerate(parent.items(), 1):
        source = f'{path} · field {i}'
        if isinstance(value, list):
            children.append((label, value, source))
        elif isinstance(value, dict):
            groups.append((label, [(k, v, f'{source} · field {j}')
                                   for j, (k, v) in enumerate(value.items(), 1)]))
        else:
            groups.append((None, [(label, value, source)]))
    names = _names([k for _, fields in groups for k, _, _ in fields])
    if 'charges_subtotal' not in names or 'total' in names:
        return None
    require(len(children) in (1, 2), _LAYOUT)
    book = _Book()
    for group, fields in groups:
        if group is not None:
            tables._validate(group)
            require(meanings._name(group) in {'summary', 'header', 'invoice', 'totals', 'settlement'} and fields,
                    _LAYOUT)
        columns = _columns([k for k, _, _ in fields])
        for (name, heading), (key, value, loc) in zip(columns, fields):
            require(isinstance(value, str) and value.strip(), _MISSING)
            budget.add([], 1, [key, value])
            book.record({name: Cell(value.strip(), loc, heading)})
    require({'invoice', 'currency'} <= book.summary, _OWNER)
    if len(children) == 2:
        _parallel(book, children, budget)
        return book.finish()
    label, items, source = children[0]
    tables._validate(label)
    require(meanings._name(label) in {'items', 'lines', 'lineitems', 'charges', 'invoicelines', 'services'}
            and items, _LAYOUT)
    rows = tables._json_rows(enumerate(items, 2), budget)
    _json_items(book, rows, enumerate(items, 2), source)
    return book.finish()


def read(raw, sheets):
    """Claim a service-charge subtotal only, preserving every printed witness."""
    if sheets is None:
        return _structured(raw)
    if not any(_candidate(rows) for _, rows in sheets):
        return None
    require(len(sheets) == 1, _LAYOUT)
    sheet, rows = sheets[0]
    title = getattr(rows, 'tab_title', '')
    require(not title or meanings._name(title) in TABS - {'paymentsummary'} or
            re.fullmatch(r'Sheet ?[0-9]+', title, re.I), _OWNER)
    return _matrix(rows, lambda n, j: f'Sheet {sheet} · row {n} · column {letter(j)}')
