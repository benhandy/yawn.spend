"""Bind heterogeneous invoice records to one ledger, without interpreting numbers.

An invoice envelope can supply missing ownership to its own schedules. Peers in
a record stream or a posting register must each carry their own ownership.
"""
import re

from . import classified_records, meanings, tables
from .charges import Invalid, SUPPORTED, letter, require
from .normalize import CONTROLS, SCOPE, TABS, Cell, Ledger, _dimension, _period
from .shapes import Block

_FIELDS = {'billto':'bill_to', 'taxamount':'tax', 'paymentamount':'invoice_paid',
           'creditamount':'credit_amount', 'eventtype':'kind', 'record':'kind',
           'eventid':'event', 'transactionid':'event', 'recordid':'event',
           'receiptid':'receipt', 'paymentid':'receipt', 'paymentreference':'receipt',
           'amount':'amount'}
_TAGS = {'charge':'charge', 'usage':'charge', 'service':'charge', 'line':'item', 'item':'item',
         'lineitem':'item', 'header':'header', 'invoice':'header', 'summary':'header',
         'totals':'header', 'invoicetotal':'total', 'amountdue':'due', 'balancedue':'due',
         'payment':'invoice_paid', 'paymentreceived':'invoice_paid', 'tax':'tax',
         'credit':'credit_amount', 'discount':'discount'}
_LABELS = {
    'invoice_paid': {'payment', 'paymentreceived', 'bankreceipt', 'receipt', 'invoicepayment'},
    'credit_amount': {'credit', 'serviceallowance', 'servicecredit', 'invoicecredit', 'promotionalcredit'},
    'discount': {'discount', 'invoicediscount', 'volumediscount'},
    'tax': {'tax', 'salestax', 'vat', 'gst', 'hst'},
    'total': {'invoicetotal', 'issued', 'invoiced', 'totalinvoiced'},
    'due': {'amountdue', 'balancedue', 'outstandingbalance', 'remaining', 'remainingbalance'},
}
_DETAILS = {'items','lines','lineitems','invoicelines','invoiceitems','charges','services',
            'usage','usageschedule','details'}
_SECTIONS = {'invoice','metadata','header','invoiceheader','summary','totals','invoicetotals'}
_SCHEDULES = {'payments':'invoice_paid', 'receipts':'invoice_paid', 'taxes':'tax',
              'adjustments':'adjustment', 'events':'event', 'disputes':'dispute'}
_PERIOD = {'period','start','end'}
_ISSUE = 'Check that each record has one clear role, identifier and amount.'
_OWNER = 'Keep each invoice, its currency and its account details together.'
_DUPLICATE = 'Check for repeated transactions or missing identifiers before adding these entries.'
_TOTAL = re.compile(rb'"(?:invoice[ _-]?total(?:[ _-]?amount)?|total[ _-]?invoiced|total[ _-]?invoice[ _-]?amount)"', re.I)


def _roles(labels):
    return tuple(_FIELDS.get(meanings._name(label), role)
                 for label, role in zip(labels, meanings.roles(labels)))


def _row(labels, values, location, *, columns=None, positions=None):
    names = columns or _roles(labels)
    require(all(names) and len(set(names)) == len(names), f'{location}. {_ISSUE}')
    row = {}
    for i, (label, name, value) in enumerate(zip(labels, names, values)):
        number = positions[i] if positions else i+1
        source = f'{location} · column {letter(i)}' if columns else f'{location} · field {number}'
        if columns and not value.strip():
            continue
        require(value.strip(), f'{source}. Supply the missing value.')
        row[name] = Cell(value.strip(), source, meanings._name(label))
    return row


def _json_row(record, path, budget, positions=None):
    require(isinstance(record, dict) and record, _ISSUE)
    values = []
    for label, value in record.items():
        tables._validate(label)
        require(isinstance(value, (str, bool)), f'{path}. {_ISSUE}')
        values.append(str(value).lower() if isinstance(value, bool) else value)
    budget.add([], 1, values)
    return _row(tuple(record), values, path, positions=positions)


class _Invoice:
    def __init__(self, receipt_ids=None):
        self.receipt_ids = receipt_ids if receipt_ids is not None else set()
        self.payment_key = None
        self.line_key = None
        self.ledger = Ledger()
        self.seen = set()
        self.events = set()
        self.owner = None
        self.lines = {}
        self.flags = []

    def unique(self, namespace, cell):
        identity = namespace, cell.text.casefold()
        require(_dimension('line_id', cell.text) and identity not in self.seen,
                f'{cell.source}. {_DUPLICATE}')
        self.seen.add(identity)

    def header(self, row):
        require(row.keys() <= SCOPE | CONTROLS.keys() | _PERIOD, _ISSUE)
        if _PERIOD & row.keys():
            require(all(row[k].heading.startswith('billing') for k in _PERIOD & row.keys()), _ISSUE)
            _period(row)
        self.ledger.record(row, _dimension)

    def accept(self, row, section='event', *, child=False):
        ledger = self.ledger
        scope = SCOPE & row.keys()
        if child:
            require(scope <= self.owner, _OWNER)
        else:
            if self.owner is None:
                self.owner = scope
            require(scope == self.owner and {'invoice','currency'} <= scope, _OWNER)
        tag = row.pop('kind', None)
        role = _TAGS.get(meanings._name(tag.text)) if tag else ''
        require(role is not None, _ISSUE)
        if section == 'adjustment':
            require(role in {'invoice_paid','credit_amount','discount','tax'}, _ISSUE)
        elif section != 'event':
            require(not role or role == section or section == 'item' and role == 'charge', _ISSUE)
            role = role or section
        elif not role:
            role = 'item' if 'service' in row else 'header'

        event = row.pop('event', None)
        if event:
            self.unique('event', event)
        receipt = row.pop('receipt', None)
        if receipt:
            require(role == 'invoice_paid', _ISSUE)
            self.unique('receipt', receipt)
        if role == 'invoice_paid':
            # A transaction may have a receipt and a separate event ID.
            # Neither can identify a second payment on a sibling invoice.
            references = {cell.text.casefold() for cell in (receipt,event) if cell}
            require(not references & self.receipt_ids, _DUPLICATE)
            self.receipt_ids.update(references)

        if role == 'header':
            self.header(row)
            return
        if role == 'dispute':
            require(row.keys() <= SCOPE | {'line_id','disputed','included'} and
                    {'line_id','disputed','included'} <= row.keys(), _ISSUE)
            ledger.record(row, _dimension)
            self.flags.append(row)
            return
        if role in ('item','charge'):
            self.item(row, role, tag, event)
            return
        self.control(row, role, receipt or event)

    def item(self, row, role, tag, event):
        require('service' in row and not CONTROLS.keys() & row.keys(), _ISSUE)
        if _PERIOD & row.keys():
            labels = {row[k].heading.startswith('billing') for k in _PERIOD & row.keys()}
            require(len(labels) == 1, 'Keep billing dates separate from service dates.')
        if role == 'charge':
            row['kind'] = Cell('charge', (tag or row['service']).source, 'type')
        if 'line_id' in row:
            self.unique('line', row['line_id'])
            self.lines[row['line_id'].text] = row
        elif event:
            row['line_id'] = event
        namespace = row['line_id'].heading if 'line_id' in row else ''
        require(self.line_key in (None, namespace), _DUPLICATE)
        self.line_key = namespace
        self.ledger.record(row, _dimension)
        self.ledger.lines.append(row)

    def control(self, row, role, reference):
        ledger = self.ledger
        if role in row:
            require('amount' not in row, _ISSUE)
            row['amount'] = row.pop(role)
        else:
            require('amount' in row and row['amount'].heading == 'amount', _ISSUE)
        require(role in _LABELS and row.keys() <= SCOPE | {'amount','service'}, _ISSUE)
        if 'service' in row:
            require(meanings._name(row['service'].text) in _LABELS[role], _ISSUE)
        amount = row.pop('amount')
        if role == 'invoice_paid' and reference:
            namespace = reference.heading
            require('invoice_paid' not in self.events and self.payment_key in (None, namespace), _DUPLICATE)
            self.payment_key = namespace
            ledger.receipts.append(amount)
        else:
            # A second event is not a repeated assertion. In particular, two
            # unnumbered payments cannot be deduplicated by amount.
            if role not in ('total','due'):
                require(role not in self.events and not (role == 'invoice_paid' and ledger.receipts),
                        _DUPLICATE)
                self.events.add(role)
            row[role] = amount
        ledger.record(row, _dimension)

    def finish(self):
        ledger = self.ledger
        require({'invoice','currency'} <= ledger.scope.keys() and ledger.lines and
                ledger.scope['currency'].text in SUPPORTED, _OWNER)
        require('billed' in ledger.controls, 'Include the printed invoice total.')
        require(not ('billing_period' in ledger.scope and 'billing_start' in ledger.scope),
                'Use one consistent billing period.')
        for note in self.flags:
            line = self.lines.get(note['line_id'].text)
            require(line and note['line_id'].heading == self.line_key and
                    not {'disputed','status','included'} & line.keys() and
                    note['disputed'].text.lower() in ('true','yes','disputed'), _ISSUE)
            line.update(disputed=note['disputed'], included=note['included'])
        return ledger


def register(block: Block) -> Ledger | None:
    """Claim registers with explicit invoice-total events, not arbitrary type columns."""
    names = _roles(block.header)
    if not {'invoice','currency','kind','amount'} <= set(names):
        return None
    schema = set(names)
    index = names.index('kind')
    if not any(meanings._name(cells[index]) == 'invoicetotal' for _, cells in block.rows):
        return None
    require(not block.title or meanings._name(block.title) in TABS | {'register','postings','events'}
            or re.fullmatch(r'Sheet ?[0-9]+',block.title,re.I), _OWNER)
    invoice = _Invoice()
    for number, cells in block.rows:
        tables.checkpoint()
        loc = f'Sheet {block.sheet} · row {number}'
        row = _row(block.header, cells, loc, columns=names)
        require((SCOPE | {'kind','event'}) & schema <= row.keys(), _OWNER)
        role = _TAGS.get(meanings._name(row['kind'].text))
        if role == 'invoice_paid':
            require('receipt' not in schema or 'receipt' in row, _DUPLICATE)
        if role in ('item','charge'):
            require(schema - SCOPE - {'receipt'} <= row.keys(), _ISSUE)
        invoice.accept(row)
    return invoice.finish()


def _nested(record, path, budget, receipt_ids):
    """Read all named sections before allowing any child to inherit ownership."""
    invoice = _Invoice(receipt_ids)
    pending = [(record, path, '')]
    schedules = {}
    sections = set()
    while pending:
        obj, loc, section = pending.pop()
        require(isinstance(obj, dict) and obj, _ISSUE)
        fields, positions = {}, []
        for i, (label, value) in enumerate(obj.items()):
            if not isinstance(value, (dict,list)):
                fields[label] = value
                positions.append(i+1)
                continue
            require(section in ('','invoice'), _ISSUE)
            tables._validate(label)
            name = meanings._name(label)
            child = f'{loc} · field {i+1}'
            if name in _SECTIONS:
                require(name not in sections, _ISSUE)
                sections.add(name)
                pending.append((value, child, name))
                continue
            role = 'item' if name in _DETAILS else _SCHEDULES.get(name)
            require(role and role not in schedules and isinstance(value,list) and value, _ISSUE)
            schedules[role] = ('charge' if name in {'usage','charges','usageschedule'} else role, value, child)
        if fields:
            row = _json_row(fields, loc, budget, positions)
            if section == 'metadata':
                require(row.keys() <= SCOPE | _PERIOD, _ISSUE)
            invoice.header(row)
    invoice.owner = SCOPE & invoice.ledger.scope.keys()
    require({'invoice','currency'} <= invoice.owner and not {'item','event'} <= schedules.keys(), _OWNER)
    for role, rows, source in schedules.values():
        for i, obj in enumerate(rows):
            tables.checkpoint()
            row = _json_row(obj, f'{source} · entry {i+1}', budget)
            invoice.accept(row, role, child=True)
    return invoice.finish()


def read(raw: bytes) -> Ledger | list[Ledger] | None:
    """Leave rectangular invoice tables and other specialized readers untouched."""
    tables.checkpoint()
    tables._check(len(raw) <= tables.MAX_BYTES, tables.SIZE)
    if not _TOTAL.search(raw):
        return None
    try:
        records = list(tables._records(tables._decode(raw), depth=8))
    except Invalid:
        raise
    except (ValueError, RecursionError):
        raise Invalid(tables.FLAT) from None
    if not records or not all(isinstance(obj,dict) for _,obj in records):
        return None
    budget = tables._Budget()
    if any(isinstance(v,(list,dict)) for _,obj in records for v in obj.values()):
        # Categorized extensions use their own signed rates and tax bases.
        if any(classified_records._candidate(obj) for _,obj in records):
            return None
        entries = [(obj, f'Record {n-1}') for n,obj in records]
        if len(entries) == 1 and set(entries[0][0]) == {'invoices'}:
            items = entries[0][0]['invoices']
            require(isinstance(items, list) and 0 < len(items) <= 12, _OWNER)
            entries = [(obj, f'Record 1 · invoice {i+1}') for i,obj in enumerate(items)]
        require(len(entries) <= 12, 'Separate the invoices into smaller groups.')
        receipt_ids = set()
        ledgers = [_nested(obj, path, budget, receipt_ids) for obj,path in entries]
        ids = {ledger.scope['invoice'].text.casefold() for ledger in ledgers}
        require(len(ids) == len(ledgers), _OWNER)
        return ledgers if len(ledgers)>1 else ledgers[0]
    first = records[0][1]
    tag = next((k for k,v in first.items() if meanings._name(k) in classified_records._TAG
                and isinstance(v,str) and meanings._name(v) in classified_records._EVENTS[0]), None)
    if tag and any(classified_records._candidate(obj,tag) for _,obj in records):
        return None  # Existing classified streams own their signed quantity extensions.
    if 'kind' not in _roles(tuple(first)) and all(obj.keys() == first.keys() for _,obj in records):
        return None  # Rectangular JSON shares column semantics with CSV and workbooks.
    previous = None
    for i, (_, obj) in enumerate(records):
        if not i % 256:
            tables.checkpoint()
        labels = tuple(obj)
        if labels != previous:
            names = _roles(labels)
            previous = labels
        if ('total' in names and 'service' not in names or
                any(name == 'kind' and isinstance(v,str) and meanings._name(v) == 'invoicetotal'
                    for name,v in zip(names,obj.values()))):
            break
    else:
        return None
    invoice = _Invoice()
    for n, obj in records:
        tables.checkpoint()
        invoice.accept(_json_row(obj, f'Record {n-1}', budget))
    return invoice.finish()
