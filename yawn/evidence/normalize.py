"""Scoped item ledgers. A repeated control is one assertion with many witnesses."""
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date
from functools import lru_cache, partial
from hashlib import sha256
import re

from . import meanings, remittance, settlement, shapes, tables
from .charges import Invalid, Question, SUPPORTED, letter, require
from .folio import Document, key
from .ingest import SCALE, display
from .settlement import Mismatch, _show

SCOPE = {'bill_to', 'invoice', 'account', 'currency', 'issuer', 'revision'}
CONTROLS = {'charges_subtotal':'charges_subtotal', 'credit_amount':'deduction', 'subtotal':'subtotal', 'total':'billed', 'opening':'prior', 'paid':'paid', 'invoice_paid':'invoice_payment', 'due':'payable',
            'tax':'tax', 'discount':'discount', 'credit':'promotion'}
UNIT = {'quantity':('rate', 1), 'quantity_tokens':('rate_million_tokens', 1000000),
        'quantity_requests':('rate_thousand_requests', 1000)}
RATES = {r for r, _ in UNIT.values()}
TABS = {'invoice','bill','billing','statement','charges','services','summary','items',
        'details','detail','lines','invoiceitems','invoicedetails','invoicelines',
        'invoicesummary','lineitems','usage','transactions','schedule','totals','paymentsummary'}
LABEL = {'charges_subtotal':'Service subtotal', 'deduction':'Invoice credit', 'subtotal':'Subtotal', 'invoice_payment':'Invoice payment', 'billed':'Invoice total', 'prior':'Opening balance', 'paid':'Amount paid',
         'payable':'Printed due', 'tax':'Invoice tax', 'discount':'Invoice discount',
         'promotion':'Invoice credit'}


def _dimension(name, text):
    # Metadata must never carry a second financial instruction.
    if name == 'provider' and re.search(r'issuer|issuedby|invoice|billedby|supplier|payee|'
                                        r'unapproved|underinvestigation|suspended|amended', key(text)):
        return False
    if name in {'invoice','line_id','account','revision'} and (
            key(text) in {'redacted','notprovided','notavailable','tbc','invalid','overdue','withheld',
                          'masked','notknown','notgiven','placeholder','unidentified','notset','empty'} or
            re.search(r'redacted|unknown|masked|notdisclosed|notprovided|notavailable|placeholder|withheld|'
                      r'invalid|unidentified|pending|dummy|notassigned', key(text)) or
            re.fullmatch(r'(?:0+|x{2,}|(?:inv|id|ref|receipt)x{2,})', key(text)) or re.search(r'(?:^|[_.-])held$', text, re.I)):
        return False
    return (not re.search(r'\b(tax|vat|gst|not)\b', text, re.I) and
            key(text) not in {'na','tba','tbd','null','none','unknown','true','false','missing',
                              'notapplicable','unspecified','unassigned','pending','unavailable'} and
            (name not in {'invoice','account','line_id','revision'} or ' ' not in text) and
            not re.search(r'amount|thousand|million|billion|billable|included|'
                          r'never|deduct|allowance|prepaid|refunded|debit|chargeback|reversal|'
                          r'declined|failed|unallocated|unlinked|otherinvoice|bounced|writtenoff|writeoff|'
                          r'minorunit|unmatched|unassigned|unconfirmed|recalled|returned|rejected|'
                          r'nocharge|feewaived|waived|unpaid|balance|donot|testonly|rejected', key(text)) and
            re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_. /-]{0,95}', text) and
            not re.search(r'disput|contest|applie|paid|payment|unbilled|revers|prior|cancel|'
                          r'exclud|void|pending|supersed|draft|waiv|currency|refund|adjust|'
                          r'credit|discount|cents|micros|ignored|duplicate|review|appeal|forgiv|comped|settle', key(text)))


@dataclass(frozen=True, slots=True)
class Cell:
    text: str
    source: str
    heading: str


@dataclass
class Ledger:
    scope: dict[str, Cell] = field(default_factory=dict)
    controls: dict[str, list[Cell]] = field(default_factory=lambda: defaultdict(list))
    lines: list[dict[str, Cell]] = field(default_factory=list)
    repeats: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    checkpoints: list[tuple[int, Cell]] = field(default_factory=list)
    receipts: list[Cell] = field(default_factory=list)
    invoice_status: Cell | None = None
    unlinked_payment: Cell | None = None
    register: remittance.Register | None = None
    link: tuple[int, int, str] | None = None

    def record(self, row, dimension, *, item_month=False):
        for name in sorted((SCOPE | {'line_id','team','department','project','provider'}) & row.keys()):
            text = row[name].text
            # A local row ordinal may start at zero. Never apply this shortcut
            # to invoice or receipt references. _collect still checks uniqueness.
            if name == 'line_id' and re.fullmatch(r'0|[1-9][0-9]{0,95}', text):
                continue
            require(dimension(name, text),
                    f'{row[name].source}. Check the identifier or allocation for payment or status details.')
        for name in sorted(SCOPE & row.keys()):
            cell = row[name]
            previous = self.scope.setdefault(name, cell)
            if name in ('account','invoice','issuer','revision') and previous.heading != cell.heading:
                raise Mismatch(name,'Check that both tables use the same identifier, not a different reference.')
            if previous.text != cell.text:
                raise Mismatch(name, f'{previous.source} and {cell.source} disagree. '
                               'Keep each invoice, currency and account together.')
        for name in ('start','end','period'):
            if name == 'period' and item_month:
                continue
            if name in row and row[name].heading.startswith('billing'):
                cell = row[name]
                if self.scope.setdefault('billing_' + name, cell).text != cell.text:
                    raise Mismatch('period','The billing periods differ. Check the original invoice.')
        for name in sorted(CONTROLS.keys() & row.keys()):
            role = CONTROLS[name]
            cell = row[name]
            entries = self.controls[role]
            if (entries and type(entries[0].text) is type(cell.text)
                    and entries[0].text == cell.text and entries[0].heading == cell.heading):
                self.repeats[role] += 1
            else:
                entries.append(cell)

    def witnesses(self, role):
        return len(self.controls[role]) + self.repeats.get(role, 0)


def _rows(block, names, structured, *, first_only=(), sparse_paid=False):
    require(len(set(names)) == len(names) and all(names),
            'Check the extra or repeated columns. Export one clearly labeled value for each field.')
    headers = [(name, key(label), letter(j)) for j, (name,label) in enumerate(zip(names,block.header))]
    for i, (number, cells) in enumerate(block.rows):
        if i % 128 == 0:
            tables.checkpoint()
        prefix = (('Record 1 · item ' if block.sheet == 2 else 'Record ') + str(number-1)
                  if structured else f'Sheet {block.sheet} · row {number}')
        # Require the whole group on row one and blank cells thereafter.
        # Never copy a value into a later row or count an absent witness.
        skipped = set(first_only) if i else set()
        if sparse_paid and not cells[names.index('paid')].strip():
            skipped.add('paid')
        require(len(names) == len(cells) and
                all(bool(c.strip()) == (k not in skipped) for k,c in zip(names,cells)),
                f'{prefix}. Fill in missing details or ask for a complete export.')
        yield {name:Cell(c.strip(), f'{prefix} · {name.replace("_", " ")}' if structured
                         else f'{prefix} · column {column}',heading)
               for (name,heading,column),c in zip(headers,cells) if name not in skipped}


def _period(row):
    if not {'period', 'start', 'end'} & row.keys():
        return ''
    if 'period' in row:
        require('start' not in row and 'end' not in row, 'Use one service period per item.')
        dates = re.split(r' to | – | - |/', row['period'].text)
    else:
        require('start' in row and 'end' in row, 'Include both service dates.')
        require(row['start'].heading.startswith('billing') == row['end'].heading.startswith('billing'),
                'Keep billing dates separate from service dates.')
        dates = [row['start'].text, row['end'].text]
    try:
        if len(dates) == 1 and re.fullmatch(r'[0-9]{4}-[0-9]{2}', dates[0]):
            date.fromisoformat(dates[0]+'-01')
            return dates[0]
        start, end = [date.fromisoformat(d) for d in dates]
    except ValueError:
        raise Invalid('Check the service dates. Use YYYY-MM-DD.') from None
    require(start <= end and [start.isoformat(), end.isoformat()] == dates, 'Check the service period.')
    return ' to '.join(dates)


def _collect(detail, summary, structured, continuation=False, *, ambiguity=None, standalone=False):
    block, names = detail
    ledger = Ledger()
    dimension = lru_cache(maxsize=128)(_dimension)
    if summary:
        cover, fields = summary
        require(len(cover.rows) == 1 and set(fields) <= SCOPE | CONTROLS.keys(),
                'Use one invoice summary with its own items.')
        record = next(_rows(cover, fields, structured))
        ledger.record(record, dimension)
        if 'invoice' not in record:
            require(not structured and 'invoice' in names and 'total' in fields and 'due' in fields
                    and 'currency' in fields, 'Include the invoice number on the summary.')
            ledger.link = block.sheet, cover.sheet, record['total'].source
        elif not cover.parent:
            require('invoice' in names, 'Include the invoice number with the items.')
        if not cover.parent:
            require(set(fields) & SCOPE == set(names) & SCOPE - ({'invoice'} if ledger.link else set()),
                    'Include matching account and currency details on both sheets.')
    ids = set()
    stopped = False
    if ambiguity == 'provider':
        names = tuple('provider' if name == 'issuer' else name for name in names)
    sparse = ambiguity == 'provider' and 'paid' in names
    first_only = set()
    if continuation:
        # Unnumbered items still require an explicit link in _finish.
        first_only = {'invoice'} | CONTROLS.keys()
    elif standalone and not ambiguity and len(block.rows) > 1:
        # A single numbered table may print its statement once. The second
        # total selects the layout. All rows must follow it, even if a later
        # amount would agree. Never apply this to a selected invoice group.
        controls = CONTROLS.keys() & set(names)
        if ({'invoice','currency','line_id','amount'} <= set(names)
                and controls in ({'total','due'}, {'total','due','opening','paid'})
                and not block.rows[1][1][names.index('total')].strip()):
            first_only = controls
    for row in _rows(block, names, structured, first_only=first_only, sparse_paid=sparse):
        ledger.record(row, dimension, item_month=ambiguity == 'period')
        if 'kind' in row:
            kind = key(row['kind'].text)
            label = key(row['service'].text)
            if (kind, label) in {('subtotal','runningsubtotal'), ('total','invoicetotal'),
                                 ('balance','amountdue'), ('balance','balancedue')}:
                require(row.keys() <= SCOPE | {'kind','amount','service'} and 'amount' in row,
                        'Separate settlement controls from item fields.')
                if kind == 'subtotal':
                    require(ledger.lines and not stopped, 'Check the running subtotal order.')
                    ledger.checkpoints.append((len(ledger.lines), row['amount']))
                else:
                    stopped = True
                    ledger.controls['billed' if kind == 'total' else 'payable'].append(row['amount'])
                continue
        require(not stopped, 'Check charges listed after the final total.')
        if 'line_id' in row:
            identity = row['line_id'].text.casefold()
            require(identity not in ids, 'A line number repeats. Request distinct identifiers for separate charges.')
            ids.add(identity)
        # Scope and controls have already been checked and retained once.
        ledger.lines.append({k:v for k,v in row.items() if k not in SCOPE and k not in CONTROLS})
    if sparse:
        require('paid' in ledger.controls, 'Ask for the payment amount applied to this invoice.')
    require('invoice' in ledger.scope and 'currency' in ledger.scope and ledger.lines,
            'Include an invoice number, currency and itemized charges.')
    require(ledger.scope['currency'].text in SUPPORTED, 'Use one supported currency code.')
    if continuation:
        ledger.link = block.sheet, block.sheet, ledger.scope['invoice'].source
    return ledger


def _dispute(row):
    if 'included' in row:
        require(row['included'].text.lower() in ('yes','true'),
                'Check excluded or disputed lines with the issuer before adding the charges.')
    readings = set()
    for role in ('disputed','status'):
        if role in row:
            value = row[role].text.lower()
            require(value in ('yes','true','disputed','no','false','undisputed'),
                    'Check the dispute status of each item with the issuer.')
            readings.add(value in ('yes','true','disputed'))
    if len(readings) > 1:
        raise Mismatch('dispute','The dispute fields disagree. Ask for the current status of each item.')
    return True in readings


def _item(row, code, style, category):
    service = row['service']
    kind = category(service.text, code)
    if (service.heading == 'plan' and 'quantity' in row and
            row['quantity'].heading in {'seats','seatcount','licensecount'} and
            re.fullmatch(r'plan [0-9]{1,8}',service.text,re.I)):
        kind = 'charge'
    if 'list_price' in row:
        require(kind == 'charge' and settlement._number(row['list_price'].text,style) >= 0,
                'Check the published list price and the billed amount.')
        for name in ('quantity_tokens','quantity_requests'):
            count = settlement._number(row[name].text,style)
            require(count >= 0 and not count % SCALE, 'Check the recorded usage counts.')

    require(kind and ('kind' not in row or key(row['kind'].text) == kind),
            f'{service.source}. Check the type, units and inclusion of this item with the issuer.')
    line = dict(description=(service.text,service.source),
                kind=('credit' if kind in ('discount','reversal') else kind, service.source))
    if 'line_id' in row:
        line['line'] = (row['line_id'].text,row['line_id'].source)
    if period := _period(row):
        line['period'] = (period,(row.get('period') or row['start']).source)
    qtys = set() if 'list_price' in row else UNIT.keys() & row.keys()
    rates = RATES & row.keys()
    require(len(qtys) == len(rates) <= 1, 'Match each quantity to one unit price.')
    if qtys:
        name = next(iter(qtys))
        rate, basis = UNIT[name]
        require(rate in row, 'Check the number of units covered by the price.')
        meter = key(meanings.service_text(service.text))
        if basis != 1:
            incompatible = 'request|seat|licen[cs]e' if name == 'quantity_tokens' else 'token|seat|licen[cs]e'
            require(not re.search(incompatible,meter), 'The item and price use different units.')
        q, p = row[name], row[rate]
        if q.heading in {'seats','seatcount','licensecount'}:
            require(not re.search('token|request|api|inference',meter), 'Match seats to a license price.')
        if name == 'quantity_tokens':
            if 'uncached' in meter or 'noncached' in meter:
                require('cached' not in q.heading, 'Check cached and uncached usage separately.')
                meter = meter.replace('uncached','').replace('noncached','')
            for qualifier in ('input','output','cached','reasoning'):
                if qualifier in meter:
                    require(qualifier in q.heading, 'Match the token type to the item and price.')
        qty, price = settlement._number(q.text,style), settlement._number(p.text,style)
        count = basis != 1 or q.heading in {'seats','seatcount','licensecount'}
        require(qty >= 0 and price >= 0 and kind == 'charge' and (not count or qty % SCALE == 0),
                'Use positive usage and rates. Show credits as separate signed amounts.')
        line.update(qty=(q.text,q.source), rate=(p.text,p.source), basis=(str(basis),p.source))
        if 'amount' not in row:
            value, remainder = divmod(qty * price, basis * SCALE)
            require(not remainder, 'Ask the issuer for an exact line amount.')
            line['amount'] = (tables.Numeric(display(value)),p.source)
    if 'amount' in row:
        line['amount'] = (row['amount'].text,row['amount'].source)
    require('amount' in line, 'Include a charge or both quantity and unit price.')
    return line


def _materialize(ledger, style):
    """Only collapse controls after parsing every witness in the same convention."""
    fields = {k:(c.text,c.source) for k,c in ledger.scope.items()}
    code = fields['currency'][0]
    for role, cells in ledger.controls.items():
        first = cells[0]
        value = settlement._number(first.text,style)
        for i, cell in enumerate(cells[1:]):
            if i % 512 == 0:
                tables.checkpoint()
            if settlement._number(cell.text,style) != value:
                raise Mismatch(role, f'{LABEL[role]} differs at {first.source} and {cell.source}. '
                               'Ask for one consistent invoice.')
        fields[role] = first.text, first.source
    if 'payable' in fields and 'prior' not in fields:
        require(all(key(c.heading) != 'closingbalance' for c in ledger.controls['payable']),
                'Include the opening balance and account activity to check a closing balance.')
    if 'deduction' in fields:
        raw_credit, source = fields.pop('deduction')
        credit = settlement._number(raw_credit, style)
        require(credit >= 0 and 'promotion' not in fields,
                'Confirm whether the credit is a deduction or a reversal.')
        fields['promotion'] = tables.Numeric(display(-credit)), f'{source} · Credit applied as a deduction'
    if ledger.register:
        for i, cell in enumerate(ledger.register.excluded):
            if i % 128 == 0:
                tables.checkpoint()
            require(settlement._denominated(cell.text, code, style) >= 0, 'Check the receipt amounts.')
    if ledger.receipts:
        require('prior' not in fields and not ledger.unlinked_payment,
                'Separate invoice payments from account history.')
        if not {'paid','invoice_payment'} & fields.keys():
            received = sum(settlement._number(c.text, style) for c in ledger.receipts)
            fields['invoice_payment'] = (tables.Numeric(display(received)),
                                         f'Sum of receipts starting at {ledger.receipts[0].source}')
    require(not ('invoice_payment' in fields and {'paid','prior'} & fields.keys()),
            'Keep payments for this invoice separate from account activity.')
    if 'paid' in fields and 'prior' not in fields:
        fields['invoice_payment'] = fields.pop('paid')
    doc = Document(fields=[(k,*v) for k,v in sorted(fields.items())], unlinked=ledger.link)
    doc.receipts = [(c.text,c.source) for c in ledger.receipts]
    category = lru_cache(maxsize=128)(partial(meanings.category,
                                             service_schedule='charges_subtotal' in ledger.controls))
    discounts = 0
    for i, row in enumerate(ledger.lines):
        if i % 128 == 0:
            tables.checkpoint()
        line = _item(row, code, style, category)
        if 'line_discount' in row:
            amount = settlement._number(row['line_discount'].text,style)
            require(0 <= amount <= settlement._number(line['amount'][0],style),
                    'Check each line discount against its charge.')
            discounts += amount
        doc.lines.append(line)
        if _dispute(row):
            doc.disputes.append((i,line['amount'][0],(row.get('disputed') or row['status']).source))
    if 'line_discount' in ledger.lines[0]:
        source = ledger.lines[0]['line_discount'].source
        fields['discount'] = tables.Numeric(display(discounts)), f'Sum of line discounts starting at {source}'
    doc.status_column = all({'disputed','status'} & r.keys() for r in ledger.lines)
    require(len(doc.disputes) <= 10, 'Review the disputed items with the issuer.')
    if 'charges_subtotal' in fields:
        require(not {'billed','subtotal','prior','discount'} & fields.keys(),
                'Separate the service subtotal from the invoice total.')
        fields['subtotal'] = fields.pop('charges_subtotal')
    return doc, fields, settlement._read(doc, fields, style)


def _services(ledger, doc, fields, values):
    """Service subtotal before tax and credits. No adjusted invoice total is printed."""
    total, prior, paid, due, rows, disputes, printed, adjustments, receipts, credit = values
    code = fields['currency'][0]
    require(prior is None and credit is None and not disputes
            and adjustments.keys() <= {'tax','promotion'} and
            all(line['kind'][0] == 'charge' for line in doc.lines),
            'Separate service charges from other activity before checking the subtotal.')
    # Reuse the extension, duplicate, precision and printed-subtotal checks.
    # No derived invoice total is inserted as a printed control.
    lines = (total,None,paid,None,rows,disputes,printed,{},receipts,None)
    notes = settlement._check(doc, {k:v for k,v in fields.items()
                             if k not in {'payable','invoice_payment','tax','promotion'}}, lines)
    if 'provider' in ledger.lines[0]:
        notes.append(f"{ledger.lines[0]['provider'].source} · Providers describe the services. "
                     f"The issuer is listed at {ledger.scope['issuer'].source}.")
    tax, deduction = adjustments.get('tax',0), adjustments.get('promotion',0)
    require(tax >= 0 and deduction <= 0 and (paid is None or paid >= 0),
            'Check whether a payment, credit or tax was reversed.')
    changes = [('tax',tax), ('promotion',deduction)]
    if paid is not None:
        changes.append(('invoice_payment',-paid))
    expected = total + sum(value for _,value in changes)
    if due is not None and expected != due:
        raise Mismatch('payable','The service charges and adjustments do not reproduce the amount due. '
                       'Check for missing credits or payments.')
    for name,value in changes:
        if name in fields:
            notes.append(f'{fields[name][1]} · {LABEL[name]} · {_show(value,code)}')
    status = 'not_disclosed'
    if ledger.invoice_status:
        cell = ledger.invoice_status
        status = cell.text.lower().replace(' ', '_')
        require(status in {'undisputed','disputed','not_disclosed'}, 'Check the invoice dispute status.')
        notes.append(f'{cell.source} · Invoice dispute status. Individual lines were not classified.')
    if due is not None:
        notes.append(f"{fields['payable'][1]} · Printed due · {_show(due,code)}")
    facts = dict(invoice='reported', dispute=status, disputeScope='invoice',
                 payments='checked' if paid is not None and due is not None else 'unknown',
                 account='reported' if 'account' in fields else 'unknown')
    normalized = dict(charges=len(rows), controls=1)
    if paid is not None and due is not None:
        normalized['payment'] = display(paid)
    for name,role,amount in [('tax','tax',tax), ('promotion','credit',-deduction)]:
        if name in fields:
            normalized[role] = display(amount)
            facts['credits' if role=='credit' else role] = 'checked' if due is not None else 'reported'
    return notes, facts, normalized, False


def _verify(ledger, style, doc, fields, values):
    if 'charges_subtotal' in ledger.controls:
        return _services(ledger,doc,fields,values)
    total, prior, paid, due, rows, disputes, line_sum, adjustments, _, _ = values
    code = fields['currency'][0]
    require(not ('prior' in fields and 'paid' not in fields),
            'Include the payment history for this opening balance.')
    require('billed' in fields or not {'tax','promotion','discount'} & fields.keys(),
            'Include the invoice total after adjustments.')
    require(adjustments.get('tax',0) >= 0, 'Check the sign of the invoice tax.')
    taxes, credits = [], []
    sums = [0]
    for line, (_,_,amount,_) in zip(doc.lines,rows):
        sums.append(sums[-1]+amount)
        if line['kind'][0] == 'tax':
            taxes.append(amount)
        if line['kind'][0] == 'credit':
            credits.append(amount)
    require(not (taxes and 'tax' in fields or credits and {'discount','promotion'} & fields.keys()),
            'Check whether the invoice adjustments are already included in the items.')
    for count, cell in ledger.checkpoints:
        if settlement._number(cell.text,style) != sums[count]:
            raise Mismatch('subtotal', f'{cell.source}. The running subtotal differs from the items.')
    notes = []
    if 'list_price' in ledger.lines[0]:
        notes.append('Used billed amounts. Usage counts and list prices do not establish a contract rate.')
    if 'line_discount' in ledger.lines[0]:
        notes.append('Summed each line discount once before checking the invoice total.')
    settlement._item_tax(doc,rows,line_sum-sum(taxes),code,notes)
    # A missing settlement component is not a zero payment. Keep independently
    # checked charges separate from any unexplained printed balance.
    gap = due is not None and paid is None and due != total
    if gap:
        values = (*values[:3], None, *values[4:])
    # A signed invoice credit uses the existing deduction arithmetic. Its
    # purpose (for example a promotion) cannot be inferred from its sign.
    notes.extend(note.replace('Promotional credit', 'Invoice credit')
                 for note in settlement._check(doc,fields,values))
    for role in sorted(ledger.controls):
        cells = ledger.controls[role]
        if ledger.witnesses(role) > 1:
            notes.insert(0, f'{cells[0].source} · {LABEL[role]} · {ledger.witnesses(role)} matching entries, counted once.')
    if ledger.receipts:
        notes.append(f'{len(ledger.receipts)} identified receipts checked against this invoice.')
    if ledger.checkpoints:
        notes.append(f'{len(ledger.checkpoints)} running subtotals checked and excluded from charges.')
    if paid is not None and prior is None:
        notes.append('Payment shown on this invoice only. Account history was not checked.')
    if ledger.link:
        notes.insert(0,'You confirmed the unnumbered items belong to this invoice.'
                     if ledger.link[0] == ledger.link[1] else
                     'You confirmed that the summary and items belong together.')
    checked = due is not None and not gap
    facts = dict(invoice='confirmed' if ledger.link else 'reported',
                 dispute='disputed' if disputes else 'undisputed' if doc.status_column else 'not_disclosed',
                 payments='checked' if paid is not None and checked else 'unknown',
                 period='reported' if 'period' in doc.lines[0] else 'unknown',
                 account='reported' if 'account' in fields else 'unknown',
                 allocation='reported' if {'department','project','team','cost_center'} & ledger.lines[0].keys() else 'unknown')
    normalized = dict(charges=len(rows),controls=int('billed' in fields))
    if paid is not None and checked:
        normalized['payment'] = display(paid)
    if taxes or 'tax' in fields:
        normalized['tax'] = display(sum(taxes)+adjustments.get('tax',0))
        facts['tax'] = 'checked'
    if credits or {'promotion','discount'} & fields.keys():
        normalized['credit'] = display(-sum(credits)-adjustments.get('promotion',0)+adjustments.get('discount',0))
        facts['credits'] = 'checked'
    return notes, facts, normalized, gap


def _present(ledger, choices, item, raw, *, pending_scope=False):
    readings = {}
    numeric = set(CONTROLS) | UNIT.keys() | RATES | {'amount','list_price','line_discount'}
    def amounts(*, money_only=False):
        for row in ledger.lines:
            for name, cell in row.items():
                if name in numeric and not (money_only and name in UNIT):
                    yield cell
        for cells in ledger.controls.values():
            yield from cells
        yield from ledger.receipts
        if ledger.register:
            yield from ledger.register.excluded
        for _, cell in ledger.checkpoints:
            yield cell

    localized = any(not isinstance(c.text,tables.Numeric) and (',' in c.text or '.' in c.text)
                    for c in amounts())
    code = ledger.scope['currency'].text
    for style in (('dot','comma') if localized else ('dot',)):
        if localized:
            # Only numeral syntax may rule out a convention. A failed cap,
            # product or sign check must never select the other reading.
            try:
                for i, cell in enumerate(amounts()):
                    if i % 512 == 0:
                        tables.checkpoint()
                    if ',' in cell.text or '.' in cell.text:
                        settlement._denominated(cell.text, code, style)
            except Mismatch:
                raise
            except Invalid:
                continue
        readings[style] = _materialize(ledger, style)
    require(readings, settlement.FORMAT)
    ambiguous = len(readings) > 1 and readings['dot'][2] != readings['comma'][2]
    selected = choices.get('numbers') if ambiguous else next(iter(readings))
    if ambiguous:
        options = []
        selected = None
        fingerprint = sha256(raw).hexdigest()[:12]
        for style, reading in readings.items():
            try:
                *_, gap = _verify(ledger,style,*reading)
            except Mismatch as exc:
                raise Mismatch(exc.kind, 'Check the number format and the invoice arithmetic. '
                               'No difference was confirmed.') from None
            require(not gap, 'Check the payment history and number format before comparing amounts.')
            total = reading[2][0]
            token = style[0] + fingerprint
            if choices.get('numbers') == token:
                selected = style
            options.append(dict(value=token, convention=style, label='Point for decimals (1.50)' if style == 'dot'
                                else 'Comma for decimals (1,50)',detail=f'{_show(total,code)} in charges' + (' if linked' if pending_scope or ledger.link or ledger.unlinked_payment else '')))
        if not selected:
            # Display an printed monetary token, never a description,
            # identifier or a value derived from the candidate total.
            question = Question('numbers','Which decimal mark does this invoice use?',options,
                                'Both readings fit. Check a known price on the original invoice.')
            example = next((c for c in amounts(money_only=True) if type(c.text) is str and
                            re.fullmatch(r'-?[0-9]{1,3}(?:[.,][0-9]{3})+', c.text.strip())
                            and settlement._denominated(c.text, code, 'dot') !=
                            settlement._denominated(c.text, code, 'comma')), None)
            if example:
                question.data['references'] = [dict(label='Printed number', source=example.source,
                                                     display=example.text.strip())]
                for option in options:
                    amount = settlement._denominated(example.text, code, option['convention'])
                    option['example'] = f'{example.text.strip()} means {_show(amount, code)}'
            raise question
    require(selected in readings, settlement.FORMAT)
    doc, fields, values = readings[selected]
    notes, facts, normalized, gap = _verify(ledger, selected, doc, fields, values)
    total, prior, paid, due, rows, disputes = values[:6]
    show = lambda amount: _show(amount,code)
    if ambiguous:
        notes.append('You confirmed the decimal convention for this file.')
    warning = ''
    if len(disputes) == 1:
        warning = f' Review the disputed {show(next(iter(disputes))[1])} included here with the issuer.'
    elif disputes:
        warning = f' Review the {len(disputes)} disputed items included here with the issuer.'
    services = 'charges_subtotal' in ledger.controls
    if services and facts['dispute'] == 'disputed':
        warning = ' A dispute is reported. Ask the issuer which items it covers.'
    verified = due is not None and not gap
    result = dict(currency=code, total=display(total), normalized=normalized, _evidence=facts,
                  facts=['No payment authorized. No external records checked.'], reconciled=verified)
    if verified:
        result.update(title=show(due), caption='Amount due', due=display(due), contested=bool(disputes),
                      invoice_only=prior is None, due_authority='printed and checked',
                      bridge=[dict(label=label,amount=show(n)) for label,n in zip(
                          settlement.LABELS, (total,prior,-paid if paid is not None else None,due))
                          if n is not None])
        # Keep the source control distinguishable from the checked result,
        # even when both represent the same amount.
        if 'payable' in fields:
            result['printedDue'] = display(settlement._number(fields['payable'][0], selected))
        detail = ('One item agrees' if len(rows)==1 else f'{len(rows):,} items agree') + ' with the printed balance.'
        if prior is not None or paid is not None:
            detail = 'The charges and account activity reconcile to the printed balance.' if prior is not None else (
                'The charges less the recorded payment match the printed amount due.')
        if services:
            result['contested'] = facts['dispute'] == 'disputed'
            result['bridge'][0]['label'] = 'Service charges'
            for name, label in (('promotion','Applied credits'),('tax','Tax')):
                if name in values[7]:
                    result['bridge'].insert(1,dict(label=label,amount=show(values[7][name])))
            detail = 'Service charges match the subtotal. We checked the balance separately.'
        if 'billed' in fields and ledger.witnesses('billed') > 1:
            detail = 'We counted the repeated invoice total once.'
        if ledger.link:
            detail = ('You linked the unnumbered items. ' if ledger.link[0] == ledger.link[1]
                      else 'You linked the summary to these items. ') + detail
        result['detail'] = detail + warning
    else:
        require(not ledger.link, 'Ask for an invoice number and a complete balance on the summary.')
        result.update(title=show(total), caption=('in checked charges' if 'billed' in fields else
                      'in itemized charges') + ' · Balance unverified',
                      detail='Add the statement with the final amount due.' + warning)
        if 'billed' in fields or services:
            result['checkedItemSum'] = display(total)
        if gap:
            result.update(ready=False,conflict='payable',printedDue=display(due),
                          detail=f'The invoice shows {show(due)} due. Ask the issuer to explain the '
                                 f'{show(abs(total-due))} difference.' + warning)
            notes.append('The difference is unexplained. No payment was inferred.')
    drivers = [(v[2],i) for i,(v,line) in enumerate(zip(rows,doc.lines))
               if line['kind'][0]=='charge' and v[2]>0]
    if drivers and not gap:
        amount, index = max(drivers)
        location = doc.lines[index]['amount'][1]
        result['driver'] = dict(amount=show(amount),
                                reason=f'{location}. This is the largest individual charge before adjustments.',
                                next='Check its usage and rate against the contract.')
    from .claims import invoice
    result['evidence'] = invoice(ledger, doc, fields, values, gap, ambiguous)
    if services and not verified:
        result.update(caption='in checked services · Balance unverified',
                      detail='The service subtotal agrees. Add a statement showing the balance.' + warning)
    if not services and 'billed' not in fields and not verified and not gap:
        result['detail'] = 'These items add up. Add the invoice total and amount due to check the bill.' + warning
    item.update(role='Invoice',notes=notes)
    return result


def _lookup(block):
    return (block.title.lower() in {'lookup','lookups','regions','codes'} and
            {key(h) for h in block.header} <= {'region','code','regioncode','regionname'} and
            all(_dimension('lookup', text) and re.fullmatch(r'[A-Za-z]{1,32}|[0-9]{1,5}', text)
                for _, cells in block.rows for text in cells))


def review(raw, sheets, choices, item):
    """Claim only positively identified invoice tables. Never retry failed arithmetic."""
    structured = sheets is None
    if structured and len(raw) > 65536 and not re.search(
            rb'"invoice(?:[ _-]?(?:id|no|number|reference|ref|identifier))?"\s*:',raw[:16384],re.I):
        return None
    if not structured and not any('invoice' in key(c) or key(c)=='fiscaldocumentreference' for _,rows in sheets
                                  for _,cells in rows[:8] for c in cells):
        return None
    from . import recap, sections, streams
    with tables.probe() as retain:
        summary = recap.read(raw, sheets)
        if summary:
            retain()
            return _finish(summary,raw,choices,item,scope=summary.register)
    with tables.probe() as retain:
        packet = streams.read(raw) if structured else sections.read(sheets)
        if packet:
            retain()
            if isinstance(packet, list):
                return _selection(packet, raw, choices, item)
            if not structured and sum(bool(rows) for _, rows in sheets) > 1:
                # Old indexed packets carry a stable identity on every line.
                # Unindexed sections need the source-backed worksheet review.
                require(all({'invoice', 'line_id'} <= line.keys() for line in packet.lines),
                        'Check the printed invoice number and currency on each worksheet.')
            return _finish(packet, raw, choices, item)
    try:
        blocks = shapes.read(raw,sheets)
    except Invalid as exc:
        if not structured or str(exc) in (tables.VALUES,tables.SIZE):
            raise
        return None
    if not blocks:
        return None
    if not structured and len(blocks) == 1:
        require(key(blocks[0].title) != 'paymentsummary', 'Keep item charges off the payment summary.')
        register = streams.register(blocks[0])
        if register:
            return _finish(register, raw, choices, item)
    if len(blocks) == 1:
        from . import columns
        ledger = columns.read(blocks[0], structured)
        if ledger:
            return _finish(ledger, raw, choices, item)
    tableset = [(b,meanings.roles(b.header)) for b in blocks if structured or not _lookup(b)]
    # A dispute notice can support a warning without establishing either
    # the amount in dispute or a relationship to any other document.
    if len(tableset) == 1:
        notice, roles = tableset[0]
        flags = [i for i,r in enumerate(roles) if r in ('status','disputed')]
        if (len(flags)==1 and 'invoice' in roles and
                not ({'service','amount'} | UNIT.keys() | CONTROLS.keys()) & set(roles)):
            for number, cells in notice.rows:
                if cells[flags[0]].strip().lower() in ('yes','true','disputed'):
                    loc = f'Record {number-1}' if structured else f'Sheet {notice.sheet} · row {number}'
                    item.update(role='Dispute notice', notes=[f'{loc} · Dispute reported. No charges added.'])
                    view = dict(ready=False, reconciled=False, title='Dispute reported.',
                                detail='Ask for an itemized bill showing whether the disputed charge is included.',
                                _evidence=dict(dispute='disputed'))
                    return 'statement',dict(count=len(notice.rows),view=view)
    details = [(b,n) for b,n in tableset if 'service' in n and not b.parent]
    if len(details) != 1 or not any('invoice' in n for b,n in tableset):
        return None
    detail = details[0]
    block, names = detail
    require(key(block.title) != 'paymentsummary', 'Keep the items separate from the payment summary.')
    others = [entry for entry in tableset if entry[0] is not block]
    if len(others)>1 or (others and not {'total','due'} & set(others[0][1])):
        return None
    if any(not all(n) for b,n in tableset):
        # Existing specialized registers include subtotals, payment rows and
        # allocations whose semantics are outside this reader's contract.
        if (not any('total' in n for b,n in tableset)
                or any('subtotal' in key(h) for b,_ in tableset for h in b.header)):
            return None
    strong = any({'total','due'} & set(n) for _,n in tableset)
    running = 'kind' in names and any(key(row[names.index('kind')]) == 'subtotal' for _,row in block.rows)
    if not strong and not running and any(
            key(row[names.index('service')]) in {'subtotal','total','amountdue','balancedue'}
            for _,row in block.rows):
        return None
    if not strong and not running and ('kind' in names or not (
            {'invoice','currency'} <= set(names) and all(names) and
            ('amount' in names or UNIT.keys() & set(names)) and
            ({'start','period'} & set(names) or RATES & set(names)))):
        return None
    if not structured:
        for b,_ in tableset:
            require(not b.title or key(b.title) in TABS or re.fullmatch(r'Sheet ?[0-9]+',b.title,re.I),
                    'Check the scope of each sheet. Use an item table and a matching invoice summary.')
    from . import item_scope
    ambiguity = item_scope.candidate(block, names) if not others else None
    if ambiguity != 'provider' and 'issuer' in names and 'provider' in {meanings._name(h) for h in block.header}:
        index = names.index('issuer')
        if any(row[index] != block.rows[0][1][index] for _,row in block.rows):
            raise Mismatch('issuer','Several providers appear on this bill. Ask for a shared invoice issuer '
                           'or separate statements before combining their charges.')
    continuation = False
    if not others and strong and 'invoice' in names:
        groups = defaultdict(list)
        for number, cells in block.rows:
            groups[cells[names.index('invoice')]].append((number,cells))
            require(len(groups) <= 12, 'Split this file into smaller groups of invoices.')
        if any(not ref.strip() for ref in groups):
            require(len(groups) == 2 and len(block.rows)>1 and
                    {'line_id','currency','total','due'} <= set(names) and 'kind' not in names,
                    'Ask for an invoice number on each item before comparing totals.')
            continuation = True
        elif len(groups) > 1:
            return _choose(raw,block,names,groups,structured,choices,item)
    ledger = _collect(detail, others[0] if others else None, structured, continuation,
                      ambiguity=ambiguity, standalone=len(blocks) == 1)
    scope = item_scope.describe(ambiguity, ledger) if ambiguity else None
    return _finish(ledger, raw, choices, item, scope=scope)


def _finish(ledger, raw, choices, item, *, scope=None):
    provisional = {}
    try:
        result = _present(ledger, choices, provisional, raw, pending_scope=bool(scope))
    except Mismatch as exc:
        if scope:
            raise Mismatch(exc.kind, 'The items and printed amounts disagree. Request a corrected invoice.') from None
        if ledger.link or ledger.unlinked_payment:
            raise Invalid('The records do not agree. Ask for a numbered, itemized invoice.') from None
        raise
    if ledger.unlinked_payment:
        payment = ledger.unlinked_payment
        require(result['reconciled'] and not ledger.link, 'Request a numbered receipt and complete invoice.')
        token = sha256(raw + b'\0receipt-v1\0' + choices.get('numbers','').encode()).hexdigest()
        if choices.get('payment') != token:
            receipt = _show(settlement._number(tables.Numeric(result['normalized']['payment']), 'dot'),
                            result['currency'])
            reference = ledger.scope['invoice'].source
            question = Question('payment', 'Does this payment apply to this invoice?',
                           [dict(value=token, label='Yes, apply this receipt',
                                 detail=result['title'] + ' would remain due'),
                            dict(value='separate', label='No, keep it separate',
                                 detail='No balance will be confirmed')],
                           f'The {receipt} receipt at {payment.source} has no invoice number. '
                           f'Check your records against the reference at {reference}.')
            question.data['references'] = [
                dict(label='Receipt', source=payment.source, display=receipt),
                dict(label='Invoice number', source=reference, display='On invoice only'),
            ]
            if ledger.controls.get('billed'):
                question.data['references'].insert(0, dict(label='Printed total',
                    source=ledger.controls['billed'][0].source, display=result['bridge'][0]['amount']))
            question.data['checks'] = [s for s in provisional['notes'] if
                                       ' · Printed line ' in s or ' · Invoice tax ' in s][:8]
            if choices.get('payment') == 'separate':
                # Only independent source observations survive a refused link.
                item['references'] = question.data['references']
                raise Invalid('Receipt kept separate. Request a remittance record naming the invoice.')
            raise question
        provisional['notes'].insert(0, f'{payment.source} · You linked the receipt to this invoice.')
        result['_evidence']['paymentLink'] = 'confirmed'
        result['detail'] = 'You linked the receipt. ' + result['detail']
    if ledger.link:
        source, summary, loc = ledger.link
        continuation = source == summary
        token = sha256(raw + b'\0summary-v1\0' + choices.get('numbers','').encode()).hexdigest()
        require(choices.get('link') != 'separate','Items kept separate. Ask for invoice numbers on each row.'
                if continuation else 'Sheets kept separate. Ask for a numbered summary.')
        if choices.get('link') != token:
            question = ('Do all the unnumbered items belong to the first invoice?' if continuation else
                        f'Does the summary on sheet {summary} belong to the items on sheet {source}?')
            reason = ('Only the first item has an invoice number.' if continuation else
                      'The summary has no invoice number.')
            raise Question('link', question,
                           [dict(value=token, label='Yes, they belong together',
                                 detail=result['title']+' due if linked' +
                                 (' · Disputed item included' if result['contested'] else '')),
                            dict(value='separate', label='No, keep them separate',
                                 detail='No balance will be confirmed')],
                           f'{loc}. {reason} Check the issuer’s records. '
                           'Matching amounts alone aren’t enough.')
    if scope:
        scope.confirm(raw, choices, result, provisional['notes'])
    item.update(provisional)
    return 'statement',dict(count=len(ledger.lines),view=result)


def _choose(raw, block, names, groups, structured, choices, item):
    # Each group must stand on its own before offering any selection.
    # Do not reveal raw invoice identifiers, merge settlements or infer owners.
    require('total' in names and 'due' in names and
            len({v.strip().casefold() for v in groups}) == len(groups),
            'Export a separate invoice with its own total and amount due.')
    ledgers = (_collect((replace(block,rows=rows),names), None, structured) for rows in groups.values())
    return _selection(ledgers, raw, choices, item)


def _selection(ledgers, raw, choices, item):
    options, results, identities = [], {}, set()
    digest = sha256(raw)
    for ledger in ledgers:
        identity = ledger.scope['invoice'].text.casefold()
        require(identity not in identities and not ledger.link and not ledger.unlinked_payment,
                'Review invoices and corrections separately.')
        identities.add(identity)
        provisional = {}
        try:
            result = _present(ledger, {}, provisional, raw)
        except Question:
            raise Invalid('Separate the invoices before confirming the number format.') from None
        require(result['reconciled'], 'Request a complete balance for each invoice.')
        loc = ledger.scope['invoice'].source
        scoped = digest.copy()
        scoped.update(loc.encode())
        token = scoped.hexdigest()[:15]
        require(token not in results, 'Separate the invoices for review.')
        results[token] = (result,provisional,len(ledger.lines))
        label = result['title'] + ' due' + (' · Disputed item included' if result['contested'] else '')
        options.append(dict(value=token,label=label,detail=loc))
    if choices.get('invoice') not in results:
        raise Question('invoice','Which invoice would you like to review?',options,
                       'Match the first item to your export. The invoices stay separate.')
    view, evidence, count = results[choices['invoice']]
    item.update(evidence)
    item['notes'].insert(0,'Only the invoice you selected is included.')
    return 'statement', dict(count=count,view=view)
