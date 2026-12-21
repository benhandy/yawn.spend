"""Read an identified payment schedule in a single-currency service statement.

An invoice reference is a join key, never a fuzzy match. A detached batch
or blank allocation remains pending even if the balance would reconcile.
"""
from dataclasses import dataclass, field
from datetime import date
from hashlib import sha256

from . import meanings, settlement, tables
from .charges import Question, require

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
