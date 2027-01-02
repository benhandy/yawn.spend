"""Settle the entire server-read mapping. Selections cannot supply or remove facts."""
import re

from . import claims, map_terms, meanings, normalize, settlement, tables
from .charges import Invalid, SUPPORTED, require
from .folio import Document, key
from .ingest import display
from .normalize import Cell, Ledger
from .trust import classify

_SCOPE = {'invoice', 'currency', 'account', 'period', 'issuer'}
_CONTROLS = {role: normalize.CONTROLS[role] for role in (
    'total', 'subtotal', 'credit', 'discount', 'tax', 'paid', 'invoice_paid', 'opening', 'due')}
_CONTROLS['closing'] = 'payable'
_LOCATION = re.compile(
    r'Sheet [0-9]+ · [A-Z]{1,3}[0-9]+|Line [0-9]+ · [0-9]+–[0-9]+|'
    r'Record [0-9]+ · [A-Z]{1,3} · line [0-9]+|'
    r'Record [0-9]+(?: · (?:Field|Item|Key) [0-9]+)+')
_REMITTANCE_LOCATION = re.compile(r'Remittance · Record [0-9]+ · [A-Z]{1,3} · line [0-9]+')
_DEDUCTION = re.compile(
    r'(?:(?:less|minus|deduct|subtract)?(?:service|invoice|promotional|promo)?credits?'
    r'(?:applied|deducted|subtracted)|(?:less|minus|deduct|subtract)(?:service|invoice)?credits?)')


def _collect(rows, style):
    ledger = Ledger()
    seen, lines = set(), set()
    receipts, disputes = [], []
    extension = {}
    for i, row in enumerate(rows):
        if not i % 128:
            tables.checkpoint()
        require(isinstance(row, (list, tuple)) and len(row) == 5 and all(isinstance(v, str) for v in row),
                'Reopen the original file to review these entries.')
        role, loc, raw, label, ref = row
        readable = _LOCATION.fullmatch(loc) or (role == 'receipt' and _REMITTANCE_LOCATION.fullmatch(loc))
        require(readable and loc not in seen, 'Check overlapping or unreadable source locations.')
        seen.add(loc)
        require(not ref or role in ('item', 'receipt'), f'{loc}. Check the invoice reference.')
        require(not extension or role == ('rate' if len(extension)==1 else 'item'),
                'Keep the quantity and unit price with their printed line amount.')
        if role in ('qty','rate'):
            require(role=='qty' or 'qty' in extension, 'Supply units with each unit rate.')
            number = settlement._number(raw,style)
            require(number > 0 if role=='qty' else number >= 0,
                    f'{loc}. Use positive units and a non-negative unit price.')
            extension[role] = Cell(raw,loc,role)
            continue
        if role in ('context', 'header', 'separate'):
            continue
        if role == 'dispute':
            disputes.append(loc)
            continue
        if role in _SCOPE:
            name = 'billing_period' if role == 'period' else role
            require(name not in ledger.scope, f'{loc}. Check repeated {role} details. Use one invoice.')
            cell = Cell(raw, loc, name)
            if role == 'period':
                normalize._period({'period': cell})
            ledger.record({role: cell}, normalize._dimension)
        elif role == 'item':
            require(label.strip(), f'{loc}. Request a service description for every charge.')
            entry = dict(service=Cell(label, loc, 'service'), amount=Cell(raw, loc, 'amount'))
            if ref:
                require(ref.casefold() not in lines, f'{loc}. Check repeated line identifiers.')
                lines.add(ref.casefold())
                entry['line_id'] = Cell(ref, loc, 'line')
                ledger.record(entry, normalize._dimension)
            entry.update(extension)
            extension.clear()
            ledger.lines.append(entry)
        elif role == 'receipt':
            receipts.append((Cell(raw, loc, role), ref))
        elif role in _CONTROLS:
            field = _CONTROLS[role]
            if role == 'credit':
                require('revers' not in key(label), f'{loc}. Separate credit reversals from deductions.')
                if settlement._amount(raw, style) > 0:
                    require(_DEDUCTION.fullmatch(key(label)),
                            f'{loc}. Confirm whether this credit is a deduction or a reversal.')
                    field = 'deduction'
            if role == 'tax':
                require('%' not in label and settlement._amount(raw, style) >= 0,
                        f'{loc}. Check the tax sign and taxable base with the issuer.')
            require(not ledger.controls.get(field) and not (
                role == 'credit' and {'deduction','promotion'} & ledger.controls.keys()),
                f'{loc}. Request one {normalize.LABEL[field].lower()}. This control repeats.')
            ledger.controls[field].append(Cell(raw, loc, role))
        else:
            raise Invalid(f'{loc}. This entry could affect the bill. Ask for its purpose, amount and sign.')
    require(not extension and len({'qty' in row for row in ledger.lines})<=1,
            'Keep quantities, unit prices and line amounts together on every service row.')
    require('invoice' in ledger.scope, 'Request the invoice number for this set of items.')
    require('currency' in ledger.scope and ledger.scope['currency'].text in SUPPORTED,
            'Request one supported billing currency.')
    require(0 < len(ledger.lines) <= 100_000, 'Include all itemized charges, up to 100,000 lines.')
    require(not lines or len(lines) == len(ledger.lines), 'Include a distinct ID for each charge.')
    return ledger, receipts, disputes


def _allocate(ledger, receipts, fields, style):
    """A matching receipt corroborates an existing payment or supplies it once."""
    invoice = ledger.scope['invoice'].text
    excluded = []
    for cell, ref in receipts:
        require(normalize._dimension('invoice', ref),
                f'{cell.source}. Ask for a remittance record naming the invoice for this receipt.')
        require(settlement._number(cell.text, style) > 0, f'{cell.source}. Check the receipt amount and sign.')
        if ref == invoice:
            require(not ledger.receipts, 'Several receipts name this invoice. Request an allocation statement.')
            ledger.receipts.append(cell)
        else:
            require(ref.casefold() != invoice.casefold() and key(ref) != key(invoice), f'{cell.source}. Check the exact invoice number.')
            excluded.append(cell.source)
    require(not receipts or ledger.receipts, 'No receipt names this invoice. Request the matching remittance.')
    require('invoice_payment' not in fields or not {'paid','prior'} & fields.keys(),
            'Separate invoice payments from account activity.')
    if ledger.receipts and not {'paid', 'invoice_payment'} & fields.keys():
        cell = ledger.receipts[0]
        fields['paid'] = cell.text, cell.source
    if 'prior' in fields:
        require('paid' in fields, 'Include the payment history for this opening balance.')
    else:
        require(not any(c.heading == 'closing' for c in ledger.controls.get('payable', ())),
                'Include the opening balance and payments for this closing balance.')
        if 'paid' in fields:
            require(ledger.receipts, 'Include the opening balance or a remittance showing payment on this invoice.')
            fields['invoice_payment'] = fields.pop('paid')
    require('payable' in fields or not {'prior','paid','invoice_payment'} & fields.keys(),
            'Request the final amount due to check the account activity.')
    return excluded


def _read(ledger, receipts, style, service_description=None):
    """Keep printed witnesses on the ledger, normalize signs only for settlement."""
    fields = {name: (cell.text, cell.source) for name, cell in ledger.scope.items()}
    fields.update({role: (cell.text, cell.source) for role, (cell,) in ledger.controls.items()})
    excluded = _allocate(ledger, receipts, fields, style)
    if 'deduction' in fields:
        raw, loc = fields.pop('deduction')
        fields['promotion'] = tables.Numeric(display(-settlement._amount(raw, style))), loc
    if 'discount' in fields:
        raw, loc = fields['discount']
        value = settlement._amount(raw, style)
        if value < 0:
            fields['discount'] = tables.Numeric(display(-value)), loc
    if 'billed' not in fields:
        require({'subtotal','payable'} <= fields.keys(),
                'Request the printed invoice total. A line sum alone cannot check new charges.')
        ledger.controls['charges_subtotal'] = ledger.controls.pop('subtotal')
    doc = Document(fields=[(k, *v) for k,v in fields.items()],
                   receipts=[(c.text, c.source) for c in ledger.receipts])
    for i, row in enumerate(ledger.lines):
        if not i % 128:
            tables.checkpoint()
        service, amount = row['service'], row['amount']
        description = re.sub(r'^[0-9]{1,8}\. +', '', service.text)
        require(not map_terms.noncurrent(description),
                f'{amount.source}. Ask whether this service belongs to the current invoice.')
        if service_description:
            description = service_description(amount.source, description)
        require(key(description) == 'creditreversal' or map_terms.digital_transfer(description) or
                meanings.category(description, fields['currency'][0], service_schedule=True) == 'charge',
                f'{service.source}. Separate adjustments and controls from service charges.')
        line = dict(description=(description, service.source), amount=(amount.text, amount.source),
                    kind=('charge', amount.source))
        for name in ('qty','rate'):
            if name in row:
                line[name] = row[name].text, row[name].source
        if 'line_id' in row:
            cell = row['line_id']
            line['line'] = cell.text, cell.source
        doc.lines.append(line)
    values = settlement._read(doc, fields, style)
    return doc, fields, values, excluded


def verify(rows, style, disputed, *, confirmed_scale=False, service_description=None):
    """Return a reviewable ordinary view or safe, source-specific recovery guidance."""
    require(style in ('dot','comma'), settlement.FORMAT)
    require(isinstance(rows, (list, tuple)), 'Review the original invoice together with its itemized charges.')
    ledger, receipts, disputes = _collect(rows, style)
    doc, fields, values, excluded = _read(ledger, receipts, style, service_description)
    excluded.extend(loc for role,loc,*_ in rows if role=='separate')
    with claims.capture() as amounts:
        try:
            checked = normalize._verify(ledger, style, doc, fields, values)
        except settlement.Mismatch as exc:
            # Keep financial details out of public reasons. The local source viewer
            # can show the original equation alongside the printed line.
            if exc.kind=='product':
                coordinate = _LOCATION.match(str(exc))
                prefix = f'{coordinate[0]}. ' if coordinate else ''
                raise Invalid(prefix + 'The quantity times the unit price differs from the printed amount. '
                              'Check this line with the issuer.') from exc
            if exc.kind == 'paid':
                location = ledger.receipts[0].source
                raise Invalid(f'{location}. The payment and receipt differ. Request a matching remittance.') from None
            location = fields[exc.kind][1]
            raise Invalid(f'{location}. The {normalize.LABEL[exc.kind].lower()} does not add up. '
                          'Check for missing entries or ask for a corrected statement.') from None
        notes, facts, normalized, gap = checked
        require(not gap, 'The amount due differs from new charges. Request the opening balance and payment history.')
        notes.extend(f'{loc} · Receipt for another invoice. Excluded.' for loc in excluded)
        notes.extend(f'{loc} · Dispute reported. Check which charges it covers.' for loc in disputes)
        facts.update(account='reported' if 'account' in fields else 'unknown',
                     period='reported' if 'billing_period' in fields else 'unknown',
                     dispute='disputed' if disputed or disputes else 'not_disclosed')
        view = _present(ledger, doc, fields, values, notes, facts, normalized, confirmed_scale)
    view['trust'] = classify(view)
    claims.bind(view, amounts)
    return view


def _present(ledger, doc, fields, values, notes, facts, normalized, confirmed_scale):
    total, prior, paid, due, rows, _, subtotal, adjustments = values[:8]
    code = fields['currency'][0]

    def show(value):
        return settlement._show(value, code)

    evidence = claims.invoice(ledger, doc, fields, values, False, confirmed_scale)
    if 'billed' not in fields:
        # The service ledger checks subtotal and due independently. Its subtotal
        # is pre-adjustment, so expose net charges as calculated, never printed.
        net = subtotal + adjustments.get('tax', 0) + adjustments.get('promotion', 0)
        evidence['facts'].append(claims.Fact('invoice', claims.Money(net, code), fields['subtotal'][1],
                                 'calculated', 'checked service subtotal and adjustments').export())
    elif 'subtotal' in fields:
        evidence['facts'].append(claims.Fact('service subtotal', claims.Money(subtotal, code), fields['subtotal'][1],
                                 'reconciled', 'sum of service lines').export())
    if 'discount' in fields and ledger.controls['discount'][0].text.startswith('-'):
        discount = next(f for f in evidence['facts'] if f['role'] == 'discount')
        discount.update(status='calculated', basis='magnitude of a signed discount')
    if confirmed_scale:
        notes.append('You confirmed the decimal convention for this file.')
    contested = facts['dispute'] == 'disputed'
    warning = (' A dispute was reported. Check the affected items with the issuer.' if contested else '')
    result = dict(ready=True, currency=code, total=display(total), normalized=normalized, contested=contested,
                  reconciled=due is not None, items=[dict(role='Invoice', notes=notes)], evidence=evidence,
                  facts=['Payment is not authorized. No external records were checked.',
                         'Printed quantities times unit prices agree. Check actual usage and contract rates separately.'
                         if 'qty' in doc.lines[0] else 'Only printed amounts were checked. Confirm usage and unit prices separately.'],
                  _evidence=facts)
    if not contested:
        result['facts'].append('Dispute status is unconfirmed.')
    if due is None:
        result.update(title=show(total), checkedItemSum=display(total), caption='Checked charges',
                      detail='Charges match the invoice total. Add the amount due to check the balance.' + warning)
    else:
        bridge = [dict(label=label, amount=show(value)) for label, value in zip(
                  settlement.LABELS, (total, prior, -paid if paid is not None else None, due)) if value is not None]
        basis = 'new charges'
        if 'billed' not in fields:
            basis = 'services before adjustments'
            bridge[0]['label'] = 'Service subtotal'
            bridge[1:1] = [dict(label=normalize.LABEL[k], amount=show(adjustments[k]))
                           for k in ('tax','promotion') if k in adjustments]
        result.update(title=show(due), caption='Amount due', due=display(due), printedDue=display(due),
                      due_authority='printed and checked', invoice_only=prior is None, bridge=bridge,
                      detail=f'{show(total)} in {basis}. The calculation matches the printed amount due.' + warning)
        if prior is None:
            result['facts'].append('Only this invoice was checked. Account history is unknown.')
    drivers = ((row[2], i) for i, row in enumerate(rows) if row[2] > 0
               and key(doc.lines[i]['description'][0]) != 'creditreversal')
    if driver := max(drivers, default=None):
        value, index = driver
        loc = doc.lines[index]['amount'][1]
        result['driver'] = dict(amount=show(value), source=loc, reason=f'{loc}. Largest individual service charge.',
                                next='Check the quantity and unit price against the contract.')
    return result
