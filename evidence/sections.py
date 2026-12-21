"""A single invoice, its item table and an optional payment schedule.

Discover sections without reading their amounts. Preserve sheet coordinates and
typed numbers, and let the shared ledger check ownership and settlement.
"""
from dataclasses import dataclass, field
import re

from . import meanings, shapes, tables
from .charges import SUPPORTED, letter, require
from .normalize import CONTROLS, RATES, SCOPE, TABS, UNIT, Cell, Ledger, _dimension, _rows


# Only inside a summary or explicitly labeled payment section. These labels
# do not establish an invoice-level adjustment in a table of line items.
_EXTRA = {
    'taxamount': 'tax', 'tax': 'tax', 'creditamount': 'credit_amount',
    'paymentamount': 'payment', 'paymentsreceived': 'paid', 'paymentreceived': 'paid',
    'receiptid': 'receipt', 'paymentid': 'receipt', 'receiptnumber': 'receipt',
    'sku': 'sku',
}
_TITLES = TABS | {'cover', 'invoices', 'invoiceheader', 'payments', 'receipts',
                  'paymentregister', 'paymentschedule', 'settlement', 'header'}
_PAIRS = {('field', 'value'), ('label', 'value'), ('attribute', 'value')}
_LINES = SCOPE | UNIT.keys() | RATES | {
    'sku', 'service', 'line_id', 'kind', 'amount', 'department', 'team', 'project', 'cost_center',
    'disputed', 'status', 'included', 'start', 'end', 'period', 'total', 'due'}
_LAYOUT = 'Keep one invoice summary, its itemized charges and any payment records clearly labeled.'
_PAYMENT = 'Include the payment currency and distinct receipt numbers for separate payments.'


def _names(labels):
    return tuple(role or _EXTRA.get(meanings._name(label), '')
                 for label, role in zip(labels, meanings.roles(labels)))


def _table(names):
    if 'service' in names and ('amount' in names or UNIT.keys() & set(names)):
        return 'items'
    if 'invoice' in names and 'total' in names:
        return 'summary'
    if 'payment' in names and ('receipt' in names or 'currency' in names):
        return 'payments'
    return ''


def _trim(cells):
    end = len(cells)
    while end and not cells[end - 1].strip():
        end -= 1
    return cells if end == len(cells) else cells[:end]


def _candidate(sheets):
    """Bound speculative work and leave standalone registers to their readers."""
    # Keep ordinary pairs of rectangular sheets in the existing reader.
    if any(getattr(rows, 'tab_title', '').lower() in {'lookup','lookups','regions','codes'}
           for _,rows in sheets):
        return False  # The rectangular reader validates each lookup column and value.
    headers = [meanings.roles(rows[0][1]) for _, rows in sheets if rows]
    rectangular = (len(sheets) == 2 and {_table(h) for h in headers} == {'summary', 'items'}
                   and all(all(h) and 'currency' in h for h in headers))
    found = set()
    for _, rows in sheets:
        for _, cells in rows[:16] + rows[max(16, len(rows) - 8):]:
            labels = _trim(cells)
            names = _names(labels)
            kind = _table(names)
            if kind == 'items':
                if any(meanings._name(label) == 'category' for label in labels):
                    return False  # Classified schedules have their own ownership reader.
                if {'invoice', 'total'} <= set(names):
                    found.add('inline')
            if kind:
                found.add(kind)
            elif len(labels) == 2:
                if names[0] in {'invoice', 'total'}:
                    found.add(names[0])
                if meanings._name(labels[0]) in {'chargeamount', 'lineamount'}:
                    found.add('items')
                # The existing statement reader supports subtotal-based
                # accounting, including tax bases, dated receipts and schedules.
                if meanings._name(labels[0]) in {'subtotal', 'invoicesubtotal', 'netamount'}:
                    return False
    if rectangular and 'payments' not in found:
        return False
    return 'items' in found and ('summary' in found or {'invoice', 'total'} <= found or
                                 {'inline', 'payments'} <= found)


@dataclass
class _Invoice:
    ledger: Ledger = field(default_factory=Ledger)
    cover: dict[str, Cell] = field(default_factory=dict)
    cover_sheet: int | None = None
    detail_sheet: int | None = None
    details: set[str] = field(default_factory=set)
    payments: set[str] = field(default_factory=set)

    def summary(self, sheet, row):
        require(self.cover_sheet in (None, sheet), _LAYOUT)
        self.cover_sheet = sheet
        for name, cell in row.items():
            if name == 'payment':
                name = 'paid'
            require(name in SCOPE | CONTROLS.keys() and name not in self.cover,
                    f'{cell.source}. Check the extra or repeated summary field.')
            self.cover[name] = cell
            self.ledger.record({name: cell}, _dimension)

    def pair(self, sheet, number, cells):
        label, value = cells
        name = _names((label,))[0]
        prefix = f'Sheet {sheet} · row {number} · column '
        require(value.strip(), _LAYOUT)
        cell = Cell(value.strip(), prefix + 'B', meanings._name(label))
        if cell.heading in {'chargeamount', 'lineamount'}:
            # Explicitly labeled charges have no product or transaction ID.
            # Keep the label as source and let settlement reject duplicates.
            require(self.detail_sheet in (None, sheet) and not self.details and
                    self.cover_sheet == sheet and 'invoice' in self.cover, _LAYOUT)
            self.detail_sheet = sheet
            self.ledger.lines.append(dict(service=Cell('Charge', prefix + 'A', cell.heading), amount=cell))
        else:
            self.summary(sheet, {name: cell})

    def table(self, sheet, kind, labels, body):
        names = _names(labels)
        require(body, _LAYOUT)
        if kind == 'payments':
            self.receipts(sheet, labels, names, body)
            return
        rows = _rows(shapes.Block(sheet, '', labels, body), names, False)
        if kind == 'summary':
            require(len(body) == 1, _LAYOUT)
            self.summary(sheet, next(rows))
        elif kind == 'items':
            require(self.detail_sheet is None and set(names) <= _LINES, _LAYOUT)
            require('invoice' in names or (self.cover_sheet == sheet and 'invoice' in self.cover),
                    'Include the invoice identifier on the separate item sheet.')
            self.detail_sheet, self.details = sheet, set(names)
            seen = set()
            for row in rows:
                if 'sku' in row:
                    require(_dimension('sku', row['sku'].text), 'Check the item code.')
                if 'line_id' in row:
                    identity = row['line_id'].text.casefold()
                    require(identity not in seen, 'Request a distinct line number for each charge.')
                    seen.add(identity)
                self.ledger.record(row, _dimension)
                self.ledger.lines.append(row)

    def receipts(self, sheet, labels, names, body):
        require(not self.payments and 'currency' in names and len(names) == len(set(names))
                and set(names) <= SCOPE | {'receipt', 'payment'}, _PAYMENT)
        self.payments = set(names)
        seen = set()
        for i, (number, cells) in enumerate(body):
            if i % 128 == 0:
                tables.checkpoint()
            # A single vacant invoice reference needs confirmation. Keep
            # original coordinates, including those after the empty cell.
            row = {name: Cell(cells[j].strip(), f'Sheet {sheet} · row {number} · column {letter(j)}',
                              meanings._name(labels[j])) for j, name in enumerate(names)
                   if name != 'invoice' or cells[j].strip()}
            require(all(cell.text for cell in row.values()) and
                    (len(body) == 1 or {'invoice', 'receipt'} <= row.keys()), _PAYMENT)
            self.ledger.record(row, _dimension)
            if 'receipt' in row:
                text = row['receipt'].text
                require(_dimension('line_id', text) and text.casefold() not in seen, _PAYMENT)
                seen.add(text.casefold())
            if 'invoice' in row:
                self.ledger.receipts.append(row['payment'])
            else:
                self.ledger.unlinked_payment = row['payment']

    def finish(self):
        ledger = self.ledger
        parent = self.cover.keys() if self.cover else self.details
        require({'invoice', 'currency', 'total'} <= parent and ledger.lines, _LAYOUT)
        require(ledger.scope['currency'].text in SUPPORTED, 'Use one supported currency code.')
        owners = {'account', 'issuer', 'revision'}
        for child in (self.details, self.payments):
            if child:
                require(child & owners == parent & owners, 'Include matching ownership details on each table.')
        if self.payments:
            require('payable' in ledger.controls and 'prior' not in ledger.controls,
                    'Separate invoice payments from account activity and include the amount due.')
            if ledger.unlinked_payment is not None:
                require(not {'paid', 'invoice_payment'} & ledger.controls.keys(), _PAYMENT)
                ledger.controls['invoice_payment'].append(ledger.unlinked_payment)
        return ledger


def _sheet(book, sheet, rows):
    title = getattr(rows, 'tab_title', '')
    require(not title or meanings._name(title) in _TITLES or
            re.fullmatch(r'Sheet ?[0-9]+', title, re.I), 'Check the scope of each sheet.')
    receipt_sheet = meanings._name(title) in {'payments','receipts','paymentregister','paymentschedule','paymentsummary'}
    current, header, body = '', (), []
    has_data = False
    for i, (number, raw) in enumerate(rows):
        if i % 128 == 0:
            tables.checkpoint()
        cells = _trim(raw)
        if not has_data and i < 8 and tuple(map(meanings._name, cells)) in _PAIRS:
            continue
        if i == 0 and len(cells) == 2 and meanings._name(cells[0]) == 'accountstatement':
            require(_dimension('customer', cells[1]) and not re.search(r'\d', cells[1]),
                    'Check the account statement heading.')
            book.ledger.record({'bill_to':Cell(cells[1].strip(), f'Sheet {sheet} · row {number} · column B',
                                               'accountstatement')}, _dimension)
            continue
        if i < 8 and not has_data and (shapes._GENERATED.fullmatch(' '.join(cells).strip()) or
                                     len(cells) == 1 and shapes._CAPTION.fullmatch(cells[0].strip())):
            continue
        has_data = True
        names = _names(cells)
        kind = _table(names)
        # A two-column table needs a clear transition to a vertical footer.
        footer = len(cells) == 2 and names[0] == 'total'
        if (current == 'payments' and len(cells) + 1 == len(header) and
                _names((header[-1],)) == ('invoice',) and not kind and not footer):
            tables._reserve_padding(1)
            cells = [*cells, '']
        if current and not kind and not footer and len(cells) == len(header):
            body.append((number, cells))
            continue
        if current:
            book.table(sheet, current, header, body)
            current, body = '', []
        if receipt_sheet:
            require(kind == 'payments', 'Keep charges off the payments sheet. Check the worksheet labels.')
        if kind:
            current, header = kind, tuple(cells)
        else:
            require(len(cells) == 2, f'Sheet {sheet} · row {number}. {_LAYOUT}')
            book.pair(sheet, number, cells)
    require(has_data, _LAYOUT)
    if current:
        book.table(sheet, current, header, body)


def read(sheets) -> Ledger | None:
    if not sheets or not _candidate(sheets):
        return None
    book = _Invoice()
    for sheet, rows in sheets:
        _sheet(book, sheet, rows)
    return book.finish()
