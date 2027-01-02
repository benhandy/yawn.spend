"""Read a single text-native statement into the existing scoped invoice ledger.

Local, supplementary recognition only. The statement must be consumed in full.
A novel line is never silently treated as padding. Controls are independent of
order, but belong to a single explicitly identified invoice and currency.
"""
import csv
from hashlib import sha256
import re

from . import folio, meanings, normalize, tables
from .charges import Invalid, Question, SUPPORTED, require
from .normalize import Cell, Ledger
from .settlement import Mismatch
from .text_notices import decode, fragments, notices, status_line


_NUMBER = r'[−-]?[0-9][0-9.,]{0,41}'
_UNIT = r'(?:[A-Z]{3}|[$€£¥])'
_AMOUNT = re.compile(rf'(?P<before>{_UNIT})?\s*(?P<amount>{_NUMBER})(?:\s*(?P<after>{_UNIT}))?')
_SUFFIX = re.compile(rf'(?<=[ \t:=|;,])(?P<value>(?:{_UNIT}\s*)?{_NUMBER}(?:\s*{_UNIT})?)$')
_REF = re.compile(
    r'(?:subject[:=]\s*)?(?:your\s+)?(?:tax\s+)?(?:invoice|statement|bill)'
    r'(?:\s+(?:number|no\.?|id|ref(?:erence)?))?(?:\s*[:#=,|;]\s*#?\s*|\s+)'
    r'([a-z0-9][a-z0-9_.-]{0,79})(?:\s*\(([a-z]{3})\))?', re.I)
_DENOMINATION = re.compile(
    r'(?:(?:invoice |billing )?currency(?: code)?|ccy|(?:all )?(?:amounts|prices)(?: are)? in|'
    r'account summary|statement summary)[ \t:=,;|]+\(?([a-z]{3})\)?', re.I)
_SECTIONS = {
    'items', 'lineitems', 'charges', 'services', 'itemizedcharges', 'itemisedcharges',
    'details', 'chargedetails', 'invoicedetails', 'summary', 'accountsummary',
    'invoicesummary', 'totals', 'breakdown', 'currentcharges', 'paymenthistory',
    'itemizedservices', 'servicecharges', 'billingdetails', 'statementsummary',
}
_SUMMARY = {
    'total':'billed', 'grandtotal':'billed', 'totalcharges':'billed',
    'currentcharges':'billed', 'newcharges':'billed', 'totalnewcharges':'billed',
    'totalcurrentcharges':'billed', 'chargetotal':'billed', 'invoicetotal':'billed',
    'totalinvoiced':'billed', 'totalfortheperiod':'billed', 'billedthisperiod':'billed',
    'chargesforthisperiod':'billed', 'totalforservices':'billed',
    'duenow':'payable', 'due':'payable', 'amountduenow':'payable',
    'balanceduenow':'payable', 'remainingbalance':'payable', 'outstandingbalance':'payable',
    'startingbalance':'prior', 'broughtforward':'prior',
    'paymentapplied':'paid', 'paymentsreceived':'paid',
    'paymentappliedtothisinvoice':'invoice_payment', 'paidonthisinvoice':'invoice_payment',
    'amountpaidonthisinvoice':'invoice_payment', 'paymentsappliedtothisinvoice':'invoice_payment',
    'invoicetax':'tax', 'vat':'tax', 'gst':'tax', 'taxes':'tax',
    'invoicecredit':'promotion', 'invoicediscount':'discount',
}
_IDENTITY = {'customer':'bill_to', 'merchant':'issuer', 'to':'bill_to', 'issuer':'issuer',
             'account':'account', 'period':'period', 'billingperiod':'period',
             'issued':'issued', 'due_date':'due_date', 'reference':'reference'}
_SYMBOLS = {'€':{'EUR'}, '£':{'GBP'}, '$':{'USD','CAD','AUD','NZD','HKD','SGD','MXN'},
            '¥':{'JPY','CNY'}}
_SEPARATOR = re.compile(r'[:=|;\t]|\.{2,}| {2,}')
_HEADER = re.compile(r'(?:description|service|item|product|details|charge|particulars)'
                     r'\s+(?:amount|cost|charge|total|line total)', re.I)


def _pieces(text):
    """Preserve every labelled value, including compact email summaries."""
    # Commas are separators only for explicitly delimited pairs. Decimal
    # punctuation and grouping within the amount go to the number reader.
    for line in re.split(r'(?<=\d)\.\s+(?=[A-Za-z])|;\s+(?=[A-Za-z])', text):
        line = line.strip()
        if line.endswith('.') and not line.endswith('..'):
            line = line[:-1]
        if line:
            yield line


def _pair(line):
    value = _SUFFIX.search(line)
    if not value:
        return None
    prefix = line[:value.start()].rstrip(' ')
    # A blank field or a second separator can conceal a formula or an
    # omitted price. Do not strip arbitrary punctuation next to a number.
    if prefix.endswith((':','=','|',';',',','\t')):
        if prefix.endswith(',') and ',' in value['value']:
            return None
        prefix = prefix[:-1].rstrip(' ')
        if prefix.endswith((':','=','|',';',',','\t')):
            return None
    elif prefix.endswith('..'):
        prefix = prefix.rstrip('.').rstrip()
    return prefix, value['value']


def _control(label):
    name = meanings._name(label)
    if not name:
        return ''
    if name in _SUMMARY:
        return _SUMMARY[name]
    role = folio.field(label)
    return role if role in {'subtotal','payable','prior','paid','tax','discount','promotion'} else ''


def _identity(role, text):
    if not normalize._dimension(role, text):
        return False
    if role == 'invoice':
        return bool(re.search('[0-9]', text)) and not re.fullmatch('0+', text)
    if role in ('issuer','bill_to'):
        return (not re.search(r'\b(?:invoice|statement|bill|due|total|hold|billing period|example|provisional|'
                              r'unofficial|unapproved|withdrawn|illustration|nonbinding|unverified|this|document|ignore|simulation|simulated|withdrawn|remit|notice|demo|caution|fictional|'
                              r'training|is|do|please|illustrative|internal|reference|issued|approved|final|nonbinding|'
                              r'pro[ -]?forma|quot\w*|preliminar\w*|draft|nonbinding|unapproved|unauthori\w*|unconfirmed|'
                              r'preview|illustrat\w*|only|investigation|unverified|nonbillable|tentative|estimate\w*|correct\w*|amend\w*|sample|history|terms|rates|units|'
                              r'revis\w*|amounts?|pricing|test|invalid|scale|expired|example|superseded|copy)\b', text, re.I)
                and not re.search(r'\b\d+[.,]\d+\b', text))
    return True


class _Statement:
    def __init__(self):
        self.ledger = Ledger()
        self.symbols = set()
        self.status = set()
        self.unlabelled = None
        self.spans = []
        self.columns = ()
        self.summary = False
        self.history = False

    def mark(self, role, fragment):
        if len(self.spans) < 300:
            self.spans.append(dict(role=role, **fragment.span()))

    def record(self, role, value, fragment):
        require(value and len(value) <= 96, tables.FORMAT)
        cell = Cell(value, fragment.source, role)
        if role in normalize.SCOPE:
            self.ledger.record({role:cell}, _identity)
        else:
            previous = self.ledger.scope.setdefault(role,cell)
            require(previous.text == value, 'Check conflicting dates and references.')
        self.mark(role, fragment)

    def currency(self, token, fragment):
        if token in _SYMBOLS:
            self.symbols.add(token)
            return
        require(token.upper() in SUPPORTED, 'Check the currency code.')
        self.record('currency', token.upper(), fragment)

    def amount(self, raw, fragment):
        match = _AMOUNT.fullmatch(raw)
        require(match, 'Check the amount and currency on each line.')
        for token in (match['before'], match['after']):
            if token:
                self.currency(token, fragment)
        return Cell(match['amount'].replace('−','-'), fragment.source, 'amount')

    def heading(self, line, fragment):
        if ref := _REF.fullmatch(line):
            # A second invoice boundary, even with the same identifier,
            # could be a reprint, an amendment or a separate document.
            require('invoice' not in self.ledger.scope and not self.ledger.lines,
                    'Separate the numbered invoices before checking the balance.')
            require(ref[1].lower() not in ('total','summary','number','charges','date','no','id'),
                    'Include the invoice number.')
            require(not re.match(r'(?:subject[:=]\s*)?(?:your\s+)?statement\b', line, re.I),
                    'Request the invoice number separately from the statement number.')
            self.record('invoice', ref[1], fragment)
            if ref[2]:
                self.currency(ref[2], fragment)
            return True
        if match := _DENOMINATION.fullmatch(line):
            self.summary = 'summary' in line.lower()
            self.history |= self.summary
            self.currency(match[1], fragment)
            return True
        head, sep, rest = re.split(r'([:=,|;\t])', line, maxsplit=1) if re.search(r'[:=,|;\t]', line) else ('','','')
        label = head.strip()
        name = meanings._name(label)
        role = _IDENTITY.get(name) or _IDENTITY.get(folio.field(label))
        if sep and role and name and not _control(label):
            value = rest.strip()
            if role == 'period':
                normalize._period({'period': Cell(value, fragment.source, role)})
            elif role in ('issued','due_date'):
                from .ingest import day
                try:
                    day(value)
                except ValueError:
                    raise Invalid('Check the invoice dates.') from None
            elif role == 'reference':
                require(name in ('po','purchaseorder','ordernumber','ponumber') and
                        _identity('invoice', value), 'Keep references to other bills separate.')
            self.record(role, value, fragment)
            return True
        return False

    def title(self, line, fragment):
        # A single unlabelled word could be a document state such as Draft.
        parts = line.split()
        require(len(parts) >= 2 and all(p[0].isupper() or p in ('of','and','the','&')
                                        for p in parts), tables.FORMAT)
        require(self.unlabelled is None, tables.FORMAT)
        self.record('issuer', line, fragment)
        self.unlabelled = fragment

    def item(self, label, value, fragment, extras=None):
        require(label and label[0].isalpha() and not re.search(r'\b(?:provisional|unapplied|'
                r'po|id|number|reference|purchase order|days?|counts?|seats? count|hours?|minutes?|cap|limit|'
                r'usage|quantity|volume|units|minimum|maximum|list|price|per|conditional|optional|tentative|forecast|possible|cancelled|duplicate|withheld|estimated|unallocated|unpaid|overpaid|'
                r'underpaid|unsettled|credited|refunded|overdue|expired|due|blocked|held|display|'
                r'invalid\w*|unassigned|minus|past|example|disabled|payout|listed|old|notes?|returned)\b', label, re.I),
                'Check the status of each charge.')
        row = dict(service=Cell(label,fragment.source,'service'), amount=self.amount(value,fragment))
        if extras:
            row.update(extras)
        self.ledger.lines.append(row)
        self.mark('item', fragment)

    def line(self, line, fragment):
        if re.fullmatch(r'[-=]{3,}', line):
            return
        tables._validate(line)
        if self.heading(line, fragment):
            return
        plain = ' '.join(line.lower().split())
        if plain in ('thank you','thanks for your business','thank you for your business'):
            return
        if _HEADER.fullmatch(plain):
            self.columns = ('service','amount')
            return
        if meanings._name(plain.removesuffix(':')) in _SECTIONS:
            self.columns = ()
            self.summary = 'summary' in plain or plain == 'totals'
            self.history |= plain in ('account summary','statement summary','payment history')
            return

        # A title may sit beside the numbered heading. No free-form footer
        # or arbitrary unpriced line is eligible for this treatment.
        parts = re.split(r' [—–|] ', ' '.join(line.split()), maxsplit=1)
        if len(parts) == 2 and any(_REF.fullmatch(p) for p in parts):
            for part in parts:
                if not self.heading(part, fragment):
                    require(not self.ledger.lines and not re.search(r'\d', part), tables.FORMAT)
                    self.title(part, fragment)
            return

        if re.search(r'\b(?:disput\w*|undisputed|contest\w*|uncontested)\b', plain):
            status = status_line(plain)
            require(status, 'Check which charges the dispute covers.')
            self.status.add(status)
            self.mark('dispute', fragment)
            return

        # Explicit extension columns must all be present and checked.
        cells = [s.strip() for s in _SEPARATOR.split(line)]
        if ',' in line and not re.search(r'[:=;|\t]', line):
            try:
                cells = [s.strip() for s in next(csv.reader([line], strict=True))]
            except csv.Error:
                raise Invalid(tables.FORMAT) from None
        if len(cells) in (2,4):
            roles = meanings.roles(tuple(cells))
            if roles in (('service','amount'),('service','quantity','rate','amount')):
                self.columns = roles
                self.summary = False
                return
            if len(cells) == 4 and len(self.columns) == 4:
                require(not _control(cells[0]) and re.fullmatch(_NUMBER, cells[1]), tables.FORMAT)
                qty = Cell(cells[1],fragment.source,'quantity')
                self.item(cells[0], cells[3], fragment, dict(quantity=qty, rate=self.amount(cells[2], fragment)))
                return

        pair = _pair(line)
        if not pair and len(cells) == 2 and line.startswith('"'):
            pair = cells
        if pair:
            label, value = pair
            label = re.sub(r'\s+(?:is|are|comes to|of)$', '', label, flags=re.I)
            label = re.sub(r'^(?:your|the) ', '', label, flags=re.I)
            if role := _control(label):
                if meanings._name(label) in ('closingbalance','accountbalance','endingbalance'):
                    self.history = True
                if role == 'paid' and meanings._name(label) not in ('amountpaid','paid','paymentsapplied','paymentapplied'):
                    self.history = True
                require(role not in self.ledger.controls or role in ('billed','subtotal','payable'),
                        'Check for repeated payments, adjustments or opening balances.')
                self.ledger.controls[role].append(self.amount(value, fragment))
                self.mark(role, fragment)
            else:
                require(not self.summary and len(self.columns) != 4, tables.FORMAT)
                self.item(label, value, fragment)
            return

        if (not self.ledger.lines and not self.ledger.controls
                and not {'issuer','currency'} & self.ledger.scope.keys()
                and not self.columns and not re.search(r'\d', line) and not self.summary):
            self.title(line, fragment)
            return
        raise Invalid(f'{fragment.source}. Ask for an itemized copy with all charges and adjustments labelled.')

    def read(self, text):
        count = 0
        for index, fragment in enumerate(fragments(text)):
            require(index < 8192 and len(fragment.text) <= tables.MAX_LENGTH, tables.SIZE)
            for line in _pieces(fragment.text):
                count += 1
                require(count <= 8192 and not tables.CONTROL.search(line), tables.SIZE)
                if count % 128 == 0:
                    tables.checkpoint()
                self.line(line, fragment)
        ledger = self.ledger
        require({'invoice','currency'} <= ledger.scope.keys() and ledger.lines and
                {'subtotal','billed'} & ledger.controls.keys(), tables.FORMAT)
        require(len(self.status) <= 1, 'The dispute statements conflict.')
        require(all(ledger.scope['currency'].text in _SYMBOLS[s] for s in self.symbols),
                'Check the currency used for amounts on this statement.')
        if {'issued','due_date'} <= ledger.scope.keys():
            from .ingest import day
            require(day(ledger.scope['issued'].text) <= day(ledger.scope['due_date'].text),
                    'Check the issue and due dates.')
        if self.history:
            require('prior' in ledger.controls and 'invoice_payment' not in ledger.controls,
                    'Request a complete account statement with an opening balance.')
        if 'paid' in ledger.controls and 'prior' not in ledger.controls:
            require('account' not in ledger.scope and not self.history,
                    'Ask for the opening balance or an invoice-specific payment reference.')
        return ledger


def _check_title(fragment, raw, choices, result):
    """A plausible title is not evidence of an issuer or finality."""
    require(choices.get('heading') != 'separate',
            'Request a final invoice with the issuer and document status explicitly labelled.')
    token = sha256(b'invoice-title-v1\0' + raw + b'\0' +
                   choices.get('numbers', '').encode()).hexdigest()
    if choices.get('heading') != token:
        question = Question('heading', 'Is this the issuer’s name?',
            [dict(value=token, label='Yes, on the final invoice',
                  detail=(result['title'] + ' would remain due' if result['reconciled']
                          else 'Only the charges could be checked')),
             dict(value='separate', label='No, keep this on hold', detail='No balance will be confirmed')],
            f'{fragment.source} has no label. Confirm only if your original identifies this as the '
            'issuer of a final bill. A draft or estimate is not a bill.')
        question.data['references'] = [dict(label='Unlabelled heading', source=fragment.source,
                                            display='Check original', span=fragment.span())]
        raise question
    result['evidence']['confirmations'].append('meaning of the heading')
    result['_evidence']['issuer'] = 'user_confirmed'
    result['detail'] = 'You identified the issuer heading. ' + result['detail']


def review(raw, choices):
    """Return a local preview for trust.classify, or abstain from this layout."""
    text = decode(raw)
    if text is None or not re.search(r'\b(?:invoice|statement|bill)\b', text, re.I):
        return None
    statement = _Statement()
    try:
        ledger = statement.read(text)
    except Invalid:
        return None

    item = dict(role='Invoice', notes=[])
    view = dict(items=[item], title='Check the statement.', caption='', detail='', facts=[],
                ready=False, reconciled=False)
    try:
        provisional = {}
        result = normalize._present(ledger, choices, provisional, raw)
        if statement.unlabelled:
            _check_title(statement.unlabelled, raw, choices, result)
        item.update(provisional)
        view['ready'] = True
        view.update(result)
    except Question as exc:
        item['question'] = exc.data
        view['title'] = 'Check one detail.'
    except Invalid as exc:
        item['error'] = str(exc)
        view['detail'] = str(exc)
        if isinstance(exc, Mismatch):
            view['conflict'] = exc.kind
    report = notices(raw)
    view['warnings'] = report['warnings']
    view['warningCoverage'] = report['coverage']
    view.setdefault('evidence', dict(facts=[], locations={}, confirmations=[]))['spans'] = statement.spans
    facts = view.setdefault('_evidence', {})
    if statement.status:
        facts.update(dispute=report['dispute'], disputeScope='invoice')
        if report['dispute'] == 'disputed':
            if view.get('reconciled'):
                view['contested'] = True
            view['detail'] = (view['detail'] + ' A dispute is reported. Confirm what it covers with the issuer.').strip()
    return view
