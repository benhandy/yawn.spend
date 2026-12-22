"""Read payment evidence embedded in a service statement or attached separately.

An invoice reference is a join key, never a fuzzy match. A detached batch
or blank allocation remains pending even if the balance would reconcile.
"""
from dataclasses import dataclass, field
from datetime import date
from hashlib import sha256
import csv
import re

from . import charges, meanings, settlement, tables
from .charges import Question, require
from .ingest import SCALE, display

_BATCH = {'servicebatch', 'serviceschedule', 'unassignedservicebatch', 'unassignedserviceschedule'}
_REGISTER = {'remittances','receipts','paymentregister','unallocatedremittances','unallocatedreceipts'}
_ROLES = {'receiptid':'receipt', 'paymentid':'receipt', 'receiptnumber':'receipt',
          'paymentamount':'payment', 'receiptamount':'payment', 'paymentdate':'date',
          'receiptdate':'date'}
_LAYOUT = 'Include a numbered service schedule and the complete receipt register for this invoice.'
_REFERENCE = 'Request matching invoice numbers on the bill and supporting schedule.'
_PAYMENT = 'Request a receipt ID, invoice number and applied amount for each payment.'


def heading(cells):
    values = [v for v in cells if v.strip()]
    return meanings._name(values[0]) if len(values) == 1 else ''


def starts_register(cells):
    return heading(cells) in _REGISTER


def starts_batch(cells):
    return heading(cells) in _BATCH


def batch(ledger, rows, i, location):
    label = heading(rows[i][1])
    require('invoice' in ledger.scope and ledger.register is None, _LAYOUT)
    ledger.register = Register()
    if label.startswith('unassigned'):
        ledger.register.batch = location(rows[i][0], next(j for j,v in enumerate(rows[i][1]) if v.strip()))
        return i+1
    require(i+1 < len(rows), _LAYOUT)
    number, cells = rows[i+1]
    ref = ledger.scope['invoice']
    populated = [(j,v.strip()) for j,v in enumerate(cells) if v.strip()]
    require(len(populated) == 2 and meanings._name(populated[0][1]) == ref.heading
            and populated[1][1] == ref.text, _REFERENCE)
    ledger.register.match = location(number, populated[1][0])
    return i+2


def receipts(ledger, rows, i, location, dimension):
    """Read through the end of the register. Do not discard unrecognized rows."""
    from .normalize import Cell
    require(i+2 < len(rows) and {'invoice','currency','issuer','bill_to'} <= ledger.scope.keys()
            and ledger.lines and 'payable' in ledger.controls
            and not {'invoice_payment','paid'} & ledger.controls.keys(), _LAYOUT)
    register = ledger.register or Register()
    ledger.register = register
    unallocated = heading(rows[i][1]).startswith('unallocated')
    header = rows[i+1][1]
    ref = ledger.scope['invoice']
    fields = {}
    for j, label in enumerate(header):
        if not label.strip():
            continue
        name = meanings._name(label)
        role = ('invoice' if name == ref.heading else 'currency' if name in ('currency','currencycode')
                else _ROLES.get(name))
        require(role and role not in fields, _PAYMENT)
        fields[role] = j
    require({'invoice','receipt','payment'} <= fields.keys(), _PAYMENT)
    require(not unallocated or i+3 == len(rows), _PAYMENT)
    identifiers = set()
    for index in range(i+2, len(rows)):
        if not index % 128:
            tables.checkpoint()
        number, cells = rows[index]
        positions = {j for j,v in enumerate(cells) if v.strip()}
        require(positions == set(fields.values()) - ({fields['invoice']} if unallocated else set()), _PAYMENT)
        values = {k: cells[j].strip() for k,j in fields.items() if j in positions}
        identity = values['receipt']
        require(dimension('line_id',identity) and identity.casefold() not in identifiers,
                'Check for missing or repeated receipt numbers.')
        identifiers.add(identity.casefold())
        if 'date' in values:
            try:
                require(date.fromisoformat(values['date']).isoformat() == values['date'], _PAYMENT)
            except ValueError:
                raise tables.Invalid('Check the receipt date. Use YYYY-MM-DD.') from None
        if 'currency' in values:
            require(values['currency'] == ledger.scope['currency'].text, 'The receipt currency differs from the bill.')
        p = fields['payment']
        payment = Cell(values['payment'], location(number,p), meanings._name(header[p]))
        if unallocated:
            register.payment = payment.source
            ledger.controls['invoice_payment'].append(payment)
        else:
            require(dimension('invoice',values['invoice']), _REFERENCE)
            if values['invoice'] == ref.text:
                ledger.receipts.append(payment)
            else:
                require(values['invoice'].casefold() != ref.text.casefold(), _REFERENCE)
                register.excluded.append(payment)
    require(ledger.receipts or register.payment, 'No receipt references this invoice. Request the matching register.')


@dataclass
class Register:
    batch: str = ''
    match: str = ''
    payment: str = ''
    excluded: list = field(default_factory=list)

    def confirm(self, raw, choices, result, notes):
        require(result['reconciled'], _LAYOUT)
        evidence = result['evidence']
        invoice = evidence['locations']['invoice']
        if self.match:
            notes.insert(0, f'{self.match} · Service schedule matches the invoice number at {invoice}.')
        if self.excluded:
            count = len(self.excluded)
            detail = 'one receipt for another invoice' if count == 1 else f'{count} receipts for other invoices'
            notes.insert(0, f'{self.excluded[0].source} · Excluded {detail}.')
        if not (self.batch or self.payment):
            return
        require(choices.get('link') != 'separate' and choices.get('payment') != 'separate',
                'Kept separate. Request the numbered service schedule and allocated receipts from the issuer.')
        digest = sha256(raw)
        digest.update(b'\0service-register-v1\0' + choices.get('numbers','').encode())
        for key, source in (('link',self.batch),('payment',self.payment)):
            if not source:
                continue
            control = digest.copy()
            control.update(key.encode())
            token = control.hexdigest()
            if key == 'link':
                question = 'Do these unassigned services belong to this invoice?'
                why = f'Check the batch at {source} against the invoice reference at {invoice}.'
                label, basis = 'Yes, my records link these services', 'service batch'
                result['_evidence']['association'] = 'user_confirmed'
            else:
                paid = settlement._number(tables.Numeric(result['normalized']['payment']), 'dot')
                question = f"Does the issuer apply this {settlement._show(paid, result['currency'])} receipt to the invoice?"
                why = (f'The payment at {source} is unallocated. Check the issuer’s allocation record '
                       f'against the invoice reference at {invoice}.')
                label, basis = 'Yes, the issuer confirms this allocation', 'payment allocation'
                result['_evidence']['paymentLink'] = 'confirmed'
            if choices.get(key) != token:
                condition = 'if both links hold' if self.batch and self.payment else 'if linked'
                raise Question(key, question, [
                    dict(value=token,label=label,detail=f"{result['title']} due {condition}"),
                    dict(value='separate',label='No, keep separate',detail='No balance will be confirmed')], why)
            evidence['confirmations'].append(basis)
            notes.insert(0, f'{source} · You confirmed the {basis} for this invoice.')
        result['detail'] = 'Based on the records you linked. ' + result['detail']
        if self.payment:
            result['facts'].append('The source marks this receipt unallocated. Bank activity was not verified.')


MAX_DETACHED_BYTES = 128_000
_DETACHED_ROWS = 200
_DETACHED_FORMAT = 'Export the remittance as one UTF-8 CSV or TSV table.'
_DETACHED_FIELDS = 'Include receipt ID, invoice number, currency and applied amount on each remittance row.'
_DETACHED_TITLES = {'remittance', 'remittances', 'remittanceadvice', 'remittanceregister',
                    'receipts', 'receiptregister', 'paymentregister', 'paymentallocations'}
_ALLOCATION_REFERENCES = {'appliedtoinvoice', 'allocatedtoinvoice', 'invoiceappliedto', 'invoiceallocatedto'}
RECEIPT_REFERENCE_VARIANTS = {'receiptreference', 'paymentref', 'remittanceref'}
_DETACHED_COLUMNS = {
    'receipt': {'receipt', 'receiptid', 'receiptnumber', 'receiptno',
                'receiptref', 'paymentid', 'paymentnumber', 'paymentreference', 'remittanceid',
                'remittancereference'} | RECEIPT_REFERENCE_VARIANTS,
    'reference': _ALLOCATION_REFERENCES | {'invoice', 'invoiceid', 'invoicenumber', 'invoiceno', 'invoiceref',
                                           'invoicereference', 'billnumber', 'billreference'},
    'currency': {'currency', 'currencycode', 'paymentcurrency', 'ccy'},
    'amount': {'amount', 'paymentamount', 'receiptamount', 'remittanceamount'},
    'allocated': {'appliedamount', 'amountapplied', 'paymentapplied', 'paymentappliedamount',
                  'amountappliedtoinvoice', 'allocatedamount', 'amountallocated', 'allocationamount',
                  'invoiceappliedamount', 'invoiceallocationamount'},
    'status': {'status', 'paymentstatus', 'receiptstatus', 'remittancestatus', 'allocationstatus'},
    'date': {'paymentdate', 'receiptdate', 'remittancedate', 'allocationdate'},
}
_DETACHED_HEADINGS = {heading: role for role, headings in _DETACHED_COLUMNS.items() for heading in headings}
_ALLOCATED = {'applied', 'allocated', 'applied to invoice', 'allocated to invoice'}
_POSITIVE_STATUS = _ALLOCATED | {'posted', 'paid', 'completed', 'settled', 'cleared', 'received'}
_REVERSED_STATUS = re.compile(r'\b(?:revers\w*|void\w*|return\w*|chargeback\w*|cancel\w*|'
                              r'declin\w*|reject\w*|fail\w*|bounc\w*|recall\w*)\b')
_PENDING_STATUS = re.compile(r'\b(?:pending|processing|scheduled|initiated|awaiting|queued|on hold)\b')


_EXPLICIT_PAYMENT_LABELS = {'payment applied', 'payments applied', 'applied payment',
                            'payment received', 'payments received', 'payment posted', 'posted payment',
                            'payment credited to invoice'}


def supports_payment_label(label, *, signed=False):
    """A negative number can be a deduction only on an explicit posting label."""
    words = ' '.join(label.casefold().split())
    return words in _EXPLICIT_PAYMENT_LABELS or (not signed and words in {'amount paid', 'paid amount'})


@dataclass(frozen=True)
class PaymentTarget:
    """Invoice coordinates and values already resolved by the invoice reader."""

    invoice: str
    invoice_source: str
    currency: str
    currency_source: str
    amount: str
    amount_source: str
    style: str
    receipt: str = ''
    receipt_source: str = ''
    payment_label: str = ''

    def view(self):
        return dict(reference=self.invoice, referenceSource=self.invoice_source,
                    currency=self.currency, currencySource=self.currency_source,
                    amount=self.amount, amountSource=self.amount_source,
                    receipt=self.receipt, receiptSource=self.receipt_source,
                    source=self.amount_source)


@dataclass(frozen=True)
class DetachedRecord:
    source: str
    cells: dict
    amount_heading: str

    def value(self, role):
        return self.cells.get(role, ('', ''))[0].strip()

    def view(self):
        result = dict(source=self.source, amountHeading=self.amount_heading)
        for role in ('receipt', 'reference', 'currency', 'amount', 'status', 'date'):
            value, source = self.cells.get(role, ('', ''))
            result[role] = value
            result[role + 'Source'] = source
        return result


def _detached_values(value, currency):
    """Keep every valid register interpretation without borrowing the invoice's locale."""
    if re.fullmatch(r'\([0-9][0-9.,]{0,24}\)', value):
        value = '-' + value[1:-1]
    if not re.fullmatch(r'-?[0-9][0-9.,]{0,24}', value):
        return {}
    unit = SCALE // (1 if currency in charges.ZERO else 1000 if currency in charges.THREE else 100)
    options = {}
    for style in ('dot', 'comma'):
        try:
            amount = settlement._number(value, style)
        except tables.Invalid:
            continue
        if amount % unit == 0:
            options[style] = amount
    return options


def _detached_status(status, allocated):
    status = ' '.join(status.casefold().split())
    if re.search(r'\brefund\w*\b', status):
        return 'This payment is marked as a refund. Request a current allocation.'
    if _REVERSED_STATUS.search(status):
        return 'This payment is marked reversed, returned, canceled or failed. Request a current allocation.'
    if _PENDING_STATUS.search(status):
        return 'This payment is marked pending. Request a posted allocation.'
    if status and status not in _POSITIVE_STATUS:
        return 'The payment status does not establish an active allocation. Request a posted allocation.'
    if not allocated:
        return 'This row shows a receipt amount. Request the amount explicitly applied to the invoice.'
    return ''


def invoice_posting_issue(label, value):
    """Keep expressly inactive invoice postings out of the deduction workflow."""
    words = ' '.join(label.casefold().split())
    if words in ('payment status', 'receipt status', 'allocation status', 'remittance status'):
        return _detached_status(value, True)
    adverse = r'pending|reversed|refunded|refund|reversal|voided|returned|canceled'
    qualified = re.fullmatch(rf'(?:payment|receipt|remittance)(?: received| applied)? '
                             rf'(?:({adverse})|\(({adverse})\))|'
                             rf'({adverse})(?: payment| receipt| remittance)?', words)
    if qualified:
        return _detached_status(next(status for status in qualified.groups() if status), True)
    return ''


@dataclass(frozen=True)
class DetachedRegister:
    rows: tuple
    allocated: bool

    def propose(self, target):
        """Identify a single scoped positive allocation before comparing dollars."""
        from . import map_terms

        result = dict(status='held', invoice=target.view(), records=[row.view() for row in self.rows])

        def hold(detail, row=None):
            return dict(result, detail=f'{row.source}. {detail}' if row else detail)

        if (not map_terms.identifier('invoice', target.invoice) or target.currency not in charges.SUPPORTED
                or not all((target.invoice_source, target.currency_source, target.amount_source))
                or target.style not in ('dot', 'comma')):
            return hold('Check the printed invoice number, currency and payment row first.')
        if target.receipt and (not target.receipt_source or not map_terms.identifier('receipt', target.receipt)):
            return hold('Check the receipt reference printed on the invoice.')

        styles = {'dot', 'comma'}
        checked = {}
        receipts = set()
        matches = []
        for row in self.rows:
            invoice = row.value('reference')
            receipt = row.value('receipt')
            currency = row.value('currency')
            if not map_terms.identifier('receipt', receipt):
                return hold('Request the exact receipt reference for every remittance row.', row)
            receipt_key = charges.key(receipt)
            if receipt_key in receipts:
                return hold('A receipt reference repeats. Request a register with each receipt listed once, '
                            'or a complete allocation statement for a split receipt.', row)
            receipts.add(receipt_key)
            if not map_terms.identifier('invoice', invoice):
                return hold('Request the exact invoice reference on every remittance row.', row)
            if currency not in charges.SUPPORTED:
                return hold('Request a supported currency code on every remittance row.', row)
            values = _detached_values(row.value('amount'), currency)
            styles.intersection_update(values)
            if not styles:
                return hold('Request a register with readable amounts and one consistent decimal format.', row)
            checked[row.source] = values

            if invoice == target.invoice:
                matches.append(row)
            elif charges.key(invoice) == charges.key(target.invoice):
                return hold('The invoice reference differs in spelling or punctuation. Request the exact reference.', row)
            if (target.receipt and charges.key(target.receipt) == receipt_key
                    and (receipt != target.receipt or invoice != target.invoice)):
                return hold('The printed receipt reference conflicts with this remittance row. Check both references.', row)

        if not matches:
            return hold('No remittance row names this invoice. Request a record naming the exact invoice reference.')
        if len(matches) != 1:
            return hold('Several remittance rows name this invoice. Request an allocation statement for the printed payment.')
        row = matches[0]
        if target.receipt and row.value('receipt') != target.receipt:
            return hold('The receipt reference differs from the one printed on the invoice.', row)
        if row.value('currency') != target.currency:
            return hold('The remittance currency differs from the invoice currency.', row)
        if reason := _detached_status(row.value('status'), self.allocated):
            return hold(reason, row)
        # A shared decimal style can be found from the register's own records.
        # The invoice's value must never decide how a receipt number is read.
        if any(len({values[style] for style in styles}) > 1 for values in checked.values()):
            return hold('The remittance number format is ambiguous. Request ungrouped decimal amounts.', row)
        value = checked[row.source][next(iter(styles))]
        try:
            invoice_value = settlement._denominated(target.amount, target.currency, target.style)
        except tables.Invalid:
            return hold('Check the amount and sign printed on the invoice payment row.')
        if value <= 0:
            return hold('Check the payment sign in the remittance. Request a positive applied amount.', row)
        if invoice_value < 0:
            if not supports_payment_label(target.payment_label, signed=True):
                return hold('Ask the issuer to clarify the payment sign and identify the invoice deduction.')
            invoice_value = -invoice_value
        if not invoice_value:
            return hold('The printed payment must show a nonzero amount applied to this invoice.')
        if value != invoice_value:
            return hold('The applied amount differs from the printed invoice payment. Request the matching allocation.', row)
        candidate = dict(row.view(), checkedAmount=tables.Numeric(display(value)))
        return dict(result, status='match', candidate=candidate,
                    detail='The remittance names this invoice and shows the matching applied payment.')


def detached(raw):
    """Read the complete table before any of its rows can become evidence."""
    from .map_grid import _delimited

    require(isinstance(raw, bytes) and 0 < len(raw) <= MAX_DETACHED_BYTES,
            'Use a remittance CSV or TSV of 128 kB or less.')
    try:
        source = raw.decode('utf-8-sig')
        delimiter = re.match(r'(?i)sep=([,;\t])(?:\r\n?|\n)', source)
        require((delimiter[1] if delimiter else tables._separator(source)) in (',', '\t'), _DETACHED_FORMAT)
        rows = list(_delimited(source))
    except (UnicodeError, csv.Error):
        raise tables.Invalid(_DETACHED_FORMAT) from None
    if rows:
        first = [meanings._name(cell) for cell in rows[0][1] if cell.strip()]
        if len(first) == 1 and first[0] in _DETACHED_TITLES:
            rows.pop(0)
    require(2 <= len(rows) <= _DETACHED_ROWS + 1, 'Use one remittance table with 1 to 200 payment rows.')
    printed_headings = rows[0][1]
    headings = [meanings._name(label) for label in printed_headings]
    roles = [_DETACHED_HEADINGS.get(heading) for heading in headings]
    require(None not in roles and len(set(roles)) == len(roles) and {'receipt', 'reference', 'currency'} <= set(roles)
            and (('amount' in roles) != ('allocated' in roles)), _DETACHED_FIELDS)
    allocated = 'allocated' in roles
    amount_heading = printed_headings[roles.index('allocated' if allocated else 'amount')]
    records = []
    for (record, line), values in rows[1:]:
        require(len(values) <= len(roles), f'Record {record}. Check the remittance row for an extra field.')
        cells = {('amount' if role == 'allocated' else role):
                 (value, f'Record {record} · {charges.letter(index)} · line {line}')
                 for index, (role, value) in enumerate(zip(roles, values))}
        day = cells.get('date', ('', ''))[0].strip()
        if day:
            try:
                require(date.fromisoformat(day).isoformat() == day, 'Use YYYY-MM-DD for remittance dates.')
            except ValueError:
                raise tables.Invalid(f'Record {record}. Use YYYY-MM-DD for remittance dates.') from None
        records.append(DetachedRecord(f'Record {record} · line {line}', cells, amount_heading))
    return DetachedRegister(tuple(records), allocated)
