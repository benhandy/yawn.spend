"""Local-only source rows for guided mapping. Never use these as a ledger.

Consume whole records, including sparse sheets and all out-of-region fields.
Only the application-side settlement check can accept a proposed meaning.
"""
import csv
import io
import re
import zipfile
from datetime import date

from . import charges, map_terms, meanings, normalize, tables
from .charges import Invalid, require
from .map_terms import identifier as _identifier, qualified


_SCOPE = {'invoice', 'account', 'currency', 'issuer', 'period', 'bill_to'}
_CONTROL = {'total', 'subtotal', 'opening', 'paid', 'invoice_paid', 'due', 'closing', 'tax', 'credit', 'discount'}
_SINGLE = _SCOPE | _CONTROL | {'status', 'note', 'date'}
_ITEM = _SCOPE | {'service', 'amount', 'line_id', 'status', 'kind', 'qty', 'rate', 'sku'}
_RECEIPT = {'receipt', 'invoice', 'currency', 'receipt_date', 'amount', 'paid'}
_FIELDS = {name: role for name, role in meanings._LOOKUP.items()
           if role in _SINGLE | _ITEM and name != 'provider'}
for _role, _names in {
    'invoice': 'billnumber billreference billid billno invoicecode taxinvoicenumber taxinvoiceno taxinvoiceid',
    'issuer': 'suppliername vendorname issuername',
    'account': 'subscriber customerid customernumber',
    'period': 'month billingcycle invoicemonth invoiceperiod usageperiod usagemonth',
    'date': 'invoicedate issuedate',
    'service': 'activity narrative productorservice detail details servicelabel work workload '
               'billingitem serviceitem activitydescription lineitem workperformed workdescription '
               'serviceprovided servicesprovided usagecategory particulars itemname',
    'sku': 'sku',
    'qty': 'qty quantity units billedunits unitsbilled billableunits billablequantity hours',
    'rate': 'unitprice unitrate rate priceperunit',
    'line_id': 'entry line entryid entrynumber',
    'amount': 'value amount amt cost charge billedamount billedcost billedvalue chargevalue extendedvalue '
              'linevalue invoicedamount invoicedvalue servicecharge billedcharge netcharge extendedprice costbilled '
              'billedtotal signedamount paymentamount receiptamount appliedamount '
              'amountbilled charges netamount netcost fee lineitemcost lineitemcharge serviceamount',
    'total': 'totalinvoice newcharges currentcharges totalcharges totalbilled totalnewcharges '
             'totalcurrentcharges invoicetotalincludingadjustments currentperiodcharges '
             'totalthisperiod totalforthisperiod currentchargestotal statementtotal '
             'total grandtotal invoiceamount totalforinvoice totalforthisinvoice totalincludingtax '
             'totalincltax totalchargesaftercreditsandtax',
    'subtotal': 'subtotal chargessubtotal servicesubtotal servicessubtotal itemssubtotal linesubtotal',
    'opening': 'previousbalancecarriedforward carriedover openingaccountbalance',
    'closing': 'closingbalance closingbalancedue closingaccountbalance accountbalance '
               'endingbalance remainingbalance outstandingbalance',
    'due': 'totalpayable invoicedue balancedueonthisinvoice duenow amountoutstanding outstandingamount lefttopay '
           'balancepayable paymentdue pleasepay remainingdue amountduenow',
    'credit': 'credit creditapplied creditsapplied servicecredit creditsdeducted promotionalcredit '
              'credits accountcredit accountcreditapplied appliedcredit lesscredit lesscreditapplied',
    'discount': 'discount discountapplied volumediscount subscriptiondiscount',
    'tax': 'tax taxes salestax vat gst hst totaltax taxamount taxcharged',
    'paid': 'payment payments paymentsreceived paymentreceived paymentsapplied paymentapplied '
            'appliedpayment lesspayment paidtodate',
    'invoice_paid': 'receivedagainstinvoice paymentreceivedforthisinvoice',
    'status': 'disputed isdisputed disputeflag invoicedisputestatus opendispute indispute billingdispute '
              'dispute disputedflag invoicedisputed',
    'note': 'note notes disputenote disputenotice invoicenote',
    'receipt': 'receiptid paymentid receiptnumber receiptno',
    'receipt_date': 'paymentdate receiptdate',
}.items():
    _FIELDS.update(dict.fromkeys(_names.split(), _role))

_TITLES = set(('invoice monthlystatement statement customerstatement billingstatement '
               'summary invoicesummary accountsummary charges details activity lineitems items '
               'servicedetail servicedetails itemizedcharges services receipts payments '
               'paymentregister remittances settlements servicecharges invoicedetails '
               'invoicelines billingsummary chargedetail chargedetails totals notes').split())
_LAYOUT = 'Keep the statement, itemized charges and receipt references in identifiable sections.'
_ID = 'Check for missing, placeholder or duplicate line and receipt identifiers.'
_PUNCTUATED = {'tax invoice no.': 'taxinvoicenumber', 'tax invoice #': 'taxinvoicenumber',
               'bill no.': 'billnumber', 'total incl. tax': 'totalincltax',
               'product/service': 'productorservice', 'product / service': 'productorservice'}


def _NAME(label):
    return _PUNCTUATED.get(label.strip().lower()) or meanings._name(label)


def _field(label):
    return _FIELDS.get(_NAME(label), '')


def _status(text, flag):
    words = ' '.join(text.lower().split()).rstrip('.')
    if flag and words in ('yes', 'true', 'open', 'active', 'disputed', 'contested', 'in dispute'):
        return 'dispute'
    if flag and words in ('no', 'false', 'none', 'closed', 'resolved', 'undisputed', 'not disclosed', 'unknown'):
        return 'context'
    if re.fullmatch(r'(?:no (?:open |current )?disputes?|not disputed|dispute (?:is )?(?:resolved|closed))', words):
        return 'context'
    if (not re.search(r'[0-9$£€¥]', words) and
            re.fullmatch(r'(?:(?:this |the )?(?:invoice|charge|item|line|service) (?:is )?)?'
                         r'(?:disputed|in dispute|under dispute|contested|open dispute|dispute (?:is )?open)', words)):
        return 'dispute'
    status = map_terms.status(text)
    return {'dispute':'dispute','undisputed':'context'}.get(status,'unknown')


def _service(label, currency):
    if map_terms.digital_transfer(label):
        return currency in charges.SUPPORTED
    if qualified(label) or map_terms.noncurrent(label) or re.search(r'\d[.,]\d|\b(?:fees?|unpaid|hold|notes?|owed|extra|duty|tip)\b', label, re.I):
        return False
    return meanings.category(label, currency, service_schedule=True) == 'charge'


def _heading(cells):
    """The complete heading defines which cells must be present on every row."""
    fields = {_field(v): i for i, v in cells.items()}
    if '' in fields or len(fields) != len(cells):
        return None
    if 'receipt' in fields:
        money = fields.keys() & {'paid', 'amount'}
        if (fields.keys() <= _RECEIPT and len(money) == 1 and
                ('paid' in money or _NAME(cells[fields['amount']]) in
                 ('amount', 'paymentamount', 'receiptamount', 'appliedamount'))):
            fields['amount'] = fields.pop(money.pop())
            return 'receipt', fields
    elif 'service' in fields:
        # A bare Total can be a line extension only in a priced schedule.
        if ({'qty', 'rate', 'total'} <= fields.keys() and 'amount' not in fields
                and _NAME(cells[fields['total']]) == 'total'
                and _NAME(cells[fields['rate']]) in ('unitprice', 'unitcost', 'unitrate')):
            fields['amount'] = fields.pop('total')
        if 'amount' not in fields or not fields.keys() <= _ITEM:
            return None
        if ('qty' in fields) != ('rate' in fields):
            return None
        name = _NAME(cells[fields['amount']])
        if 'qty' in fields and name in ('value','price','unitcost','unitprice'):
            return None
        if name == 'value' and not {'invoice', 'currency', 'line_id'} <= fields.keys():
            return None
        if name not in ('paymentamount', 'receiptamount', 'appliedamount'):
            return 'item', fields
    elif (len(fields) > 1 and fields.keys() <= _SINGLE and
          (fields.keys() & _SCOPE or fields.keys() <= _CONTROL)):
        return 'summary', fields
    return None


class _Grid:
    heading = staticmethod(_heading)

    def __init__(self):
        self.rows = []
        self.scope = {}
        self.displayed = set()
        self.lines = set()
        self.receipts = set()
        self.register = []
        self.kind = ''
        self.pending_receipt = False
        self.found = False
        self.header = None
        self.item_sheet = None
        self.names = {}
        self.sheet = None

    def add(self, role, location, value, label='', ref=''):
        require(len(self.rows) < 2 * tables.MAX_ROWS, tables.SIZE)
        self.rows.append([role, location, value, label, ref])

    def single(self, role, location, value, label, *, repeated=False):
        if role in _SCOPE or role == 'date':
            key = (_NAME(label), value)
            if repeated and role in self.emitted and self.scope.get(role) == key:
                return
            valid = _identifier(role, value)
            if role == 'currency':
                valid = value in charges.SUPPORTED
            if role == 'period':
                valid = bool(re.fullmatch(r'[1-9][0-9]{3}-(?:0[1-9]|1[0-2])', value))
            if role == 'date':
                try:
                    valid = date.fromisoformat(value).isoformat() == value
                except ValueError:
                    valid = False
            if not valid or self.scope.setdefault(role, key) != key:
                role = 'unknown'
            else:
                self.emitted.add(role)
                if role in ('bill_to', 'date') or role in self.displayed:
                    role = 'context'
                self.displayed.add(role)
        elif role in ('note', 'status'):
            role = _status(value, role == 'status')
        self.add(role, location, value, label)

    def complete(self):
        require(self.kind != 'summary' and not self.pending_receipt, _LAYOUT)

    def start(self, kind, fields, names, loc):
        self.complete()
        self.pending_receipt = kind == 'receipt'
        index = fields.get('amount', min(names))
        self.kind, self.fields, self.names = kind, fields, names
        self.found |= kind == 'item'
        select = kind == 'item' and self.header is None
        if kind == 'item':
            if select:
                self.header = names
            elif self.header != names or self.sheet != self.item_sheet:
                self.add('unknown', loc(index), names[index], ' · '.join(names.values()))
                return
            self.item_sheet = self.sheet
        self.add('header' if select else 'context', loc(index), names[index],
                 ' · '.join(v for j, v in names.items() if j != index))

    def row(self, cells, loc):
        """Consume all populated cells or emit a hold for this entire record."""
        first, *rest = cells
        label = cells[first]
        role = _field(label)
        if not rest and not self.kind:
            meta = re.fullmatch(r'([A-Za-z .#_-]{2,40}):[ ]*([A-Za-z0-9_.-]{1,96})',label)
            if meta and _field(meta[1]) in ('invoice','currency','account','date','period'):
                self.single(_field(meta[1]),loc(first),meta[2],meta[1])
                return
        if self.kind == 'summary':
            self.kind = ''
            require(cells.keys() == self.names.keys(), _LAYOUT)
            for field, index in self.fields.items():
                self.single(field, loc(index), cells[index], self.names[index])
            return
        elif self.kind and self.fields['amount'] in cells:
            index = self.fields['amount']
            if re.match(r'[+($£€¥0-9.,-]|(?:[A-Z]{3} |[A-Z]{1,2}\$)[0-9]', cells[index]):
                require(role not in _SCOPE or not re.fullmatch(r'[+0-9.,-]+',cells[index]), _LAYOUT)
                if self.data(cells, loc):
                    return
        if (len(cells) == 2 and not role and _field(cells[rest[0]]) in _SINGLE
                and not self.kind and re.fullmatch(r'[A-Z]{3}|[A-Za-z0-9_.-]*[0-9][A-Za-z0-9_.,-]*',label)):
            # Mirrored summaries have the printed heading to the right.
            self.single(_field(cells[rest[0]]),loc(first),label,cells[rest[0]])
            return
        if (len(cells) == 2 and role in _SINGLE and
                (role in ('note', 'status') or _field(cells[rest[0]]) not in _SINGLE)):
            # A sparse control row cannot repurpose a quantity or rate as money.
            if role in _CONTROL and self.kind and 'qty' in self.fields:
                require(rest[0] == self.fields['amount'], _LAYOUT)
            if role in ('subtotal','total','opening','paid','invoice_paid','due','closing'):
                self.complete()
                # Code-prefixed totals also leave the price schedule in force.
                self.kind = 'controls' if self.kind and 'qty' in self.fields else ''
            self.single(role, loc(rest[0]), cells[rest[0]], label)
            return
        heading = self.heading(cells)
        if heading:
            self.start(*heading, cells, loc)
            return
        if not rest:
            if not self.kind and all(r[0] in ('invoice','currency','account') for r in self.rows):
                if map_terms.company_caption(label):
                    self.add('context', loc(first), label)
                    return
                if not role and _NAME(label) not in _TITLES and map_terms.bare_caption(label):
                    self.add('caption', loc(first), label)
                    return
            if match := map_terms.exclusion(label,self.scope.get('invoice',('',''))[1],
                                             self.scope.get('currency',('',''))[1]):
                self.complete()
                self.kind = ''
                self.add('separate',loc(first),match['amount'],label)
                return
            if _NAME(label) in _TITLES:
                self.complete()
                self.kind = ''
                self.add('context', loc(first), label)
                return
            if _status(label, False) != 'unknown':
                self.add(_status(label, False), loc(first), label)
                return
        self.add('unknown', loc(rest[-1] if rest else first), cells[rest[-1]] if rest else label,
                 ' · '.join(list(cells.values())[:-1]))

    def data(self, cells, loc):
        if not cells.keys() <= self.names.keys():
            return False
        fields = self.fields
        values = {k: cells.get(i, '') for k, i in fields.items()}
        location = loc(fields['amount'])
        if self.kind == 'receipt':
            identity, target = values.get('receipt'), values.get('invoice', '')
            require(_identifier('receipt', identity) and identity.casefold() not in self.receipts, _ID)
            self.receipts.add(identity.casefold())
            self.pending_receipt = False
            require(not target or _identifier('invoice', target), _ID)
            if 'receipt_date' in values:
                try:
                    require(date.fromisoformat(values['receipt_date']).isoformat() == values['receipt_date'], _LAYOUT)
                except ValueError:
                    raise Invalid(_LAYOUT) from None
            self.register.append((_NAME(self.names[fields['invoice']]) if target else '', target,
                                  values.get('currency')))
            self.add('receipt', location, values['amount'],
                     ' · '.join(f'{self.names[i]} {v}' for i, v in cells.items() if i != fields['amount']), target)
            return True
        label = values['service']
        if _NAME(self.names[fields['amount']])=='value' and re.search(
                r'\b(?:hours?|bytes?|tokens?|units?|seats?|licenses?|requests?|calls?)\b$', label, re.I):
            return False
        role = _field(label)
        ref = values.get('line_id', '')
        if role in _SCOPE or role in ('note', 'status'):
            return False
        if role not in _CONTROL:
            if self.kind == 'controls' or not label:
                return False
            role = 'item'
        if 'qty' in fields:
            if role == 'item':
                if not values['qty'] or not values['rate']:
                    return False
            elif values['qty'] or values['rate']:
                raise Invalid('Check the units and unit price on the adjustment.')
        if 'kind' in values and not (role == 'item' and _NAME(values['kind']) in ('charge', 'service')):
            return False
        if 'sku' in fields:
            if role == 'item' and not map_terms.sku(values['sku']):
                return False
            if role != 'item' and values['sku']:
                return False
        if ref:
            require((re.fullmatch(r'0|[1-9][0-9]{0,95}', ref) or _identifier('line_id', ref)) and ref.casefold() not in self.lines, _ID)
            self.lines.add(ref.casefold())
        elif 'line_id' in fields and role == 'item':
            return False
        if 'sku' in fields and role == 'item':
            index = fields['sku']
            self.add('context', loc(index), values['sku'], self.names[index])
        for field, i in fields.items():
            # A summary row below a schedule can omit its service month.
            # Every item still needs the same printed period.
            if field == 'period' and role in _CONTROL and not values[field]:
                continue
            if field in _SCOPE or field == 'status':
                self.single(field, loc(i), values[field], self.names[i], repeated=True)
        if 'qty' in fields and role=='item':
            for name in ('qty','rate'):
                self.add(name,loc(fields[name]),values[name],self.names[fields[name]])
        self.add(role, location, values['amount'], label, ref if role == 'item' else '')
        if role in ('subtotal','total','opening','paid','invoice_paid','due','closing'):
            self.kind = 'controls'
        return True

    def section(self, sheet):
        self.complete()
        self.kind = ''
        self.sheet = sheet
        self.emitted = set()

    def finish(self):
        self.complete()
        heading, invoice = self.scope.get('invoice', ('', ''))
        currency = self.scope.get('currency', ('', ''))[1]
        # Currency can be printed after the schedule. Classify service
        # descriptions only after checking all copies of the currency.
        known = {}
        for n, row in enumerate(self.rows):
            if not n % 512:
                tables.checkpoint()
            if row[0] != 'item':
                continue
            label = row[3]
            if label.lower() == 'credit reversal' and re.match(r'[+0-9]', row[2]):
                continue
            if label not in known:
                if len(known) >= 1024:
                    known.clear()
                known[label] = _service(label, currency)
            if not known[label]:
                row[0] = 'unknown'
        for name, target, code in self.register:
            require((not name or name == heading) and (code is None or code == currency)
                    and (target == invoice or target.casefold() != invoice.casefold()), _LAYOUT)
        return self.rows if self.found else []


def _scan(grid, rows, position):
    for n, (index, row) in enumerate(rows):
        if not n % 512:
            tables.checkpoint()
        cells = {i: v.strip() for i, v in enumerate(row) if v.strip()}
        if cells:
            grid.row(cells, lambda i: position(index, i))


def _delimited(text):
    directive = re.match(r'(?i)sep=([,;\t])(?:\r\n?|\n)', text)
    try:
        sep = directive[1] if directive else tables._separator(text)
    except Invalid as error:
        if str(error) == tables.FORMAT:
            return
        raise
    # If all commas occur inside numbers, no comma-delimited column
    # headings exist. Leave decimal-comma prose to the bounded text reader.
    if sep == ',' and not directive and not re.search(r'(?<![0-9]),|,(?![0-9])', text):
        return
    reader = csv.reader(tables._lines(text), delimiter=sep, strict=True)
    if directive:
        next(reader)
    budget = tables._Budget()
    for record in range(1, tables.MAX_ROWS + 2):
        line = reader.line_num + 1
        cells = next(reader, None)
        if cells is None:
            return
        result = []
        budget.add(result, (record, line), cells)
        yield from result


def _sheets(raw, grid):
    sheets = tables.read(raw)
    # Comments, pictures and drawings can contain uninspected qualifications.
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(not any(re.search(r'comment|drawing|media/|chart|pivot', p, re.I)
                        for p in archive.namelist()), tables.VALUES)
        for name in archive.namelist():
            if name.startswith('xl/worksheets/') and name.endswith('.xml'):
                for _, node in tables._nodes(archive, name):
                    if node.tag.endswith(('Header','Footer')):
                        require(not (node.text or '').strip(), tables.VALUES)
    for number, rows in sheets:
        grid.section(number)
        title = _NAME(rows.tab_title)
        if getattr(grid, 'capture_titles', False) or (title not in _TITLES and not re.fullmatch(r'sheet[0-9]+', title)):
            grid.add('unknown', f'Sheet {number}', rows.tab_title)
        _scan(grid, rows, lambda row, i: f'Sheet {number} · {charges.letter(i)}{row}')


def parse(raw: bytes, *, grid=None) -> list[list[str]]:
    """No source text may cross the public error boundary."""
    require(isinstance(raw, bytes) and 0 < len(raw) <= tables.MAX_BYTES, tables.SIZE)
    if grid is None:
        grid = _Grid()
    grid.section(1)
    try:
        if raw.startswith(b'PK'):
            _sheets(raw, grid)
        else:
            text = tables._decode(raw)
            if text.lstrip().startswith(('[', '{')):
                _json(text, grid)
            elif not text.lstrip().startswith('<'):
                _scan(grid, _delimited(text),
                      lambda pos, i: f'Record {pos[0]} · {charges.letter(i)} · line {pos[1]}')
        return grid.finish()
    except Invalid:
        raise
    except (ValueError, csv.Error, RecursionError, UnicodeError, zipfile.BadZipFile):
        raise Invalid(tables.FORMAT) from None


def _json(text, grid):
    """Name JSON positions by ordinals. Private keys stay out of coordinates."""
    records = iter(tables._records(text, depth=5))
    first = next(records, None)
    require(first and isinstance(first[1], dict), tables.FLAT)
    budget = tables._Budget()

    def values(obj):
        require(isinstance(obj, dict) and obj, tables.FLAT)
        for key, value in obj.items():
            tables._validate(key)
            require(isinstance(value, (str, bool)) or value is None, tables.FLAT)
        cells = ['' if v is None else str(v).lower() if isinstance(v, bool) else v for v in obj.values()]
        out = []
        budget.add(out, 0, cells)
        require(out, tables.FLAT)
        return {i: v.strip() for i, v in enumerate(cells) if v.strip()}

    def flat(entries, kind=None):
        names = {}
        for path, obj in entries:
            cells = values(obj)
            keys = dict(enumerate(obj))
            if all(key == f'column{i+1}' for i, key in keys.items()) and not kind and not names:
                grid.row(cells, lambda i: f'{path} · Field {i+1}')
                continue
            if not names:
                names = keys
                heading = grid.heading(keys)
                require(heading and heading[0] in ('item', 'receipt') and
                        (not kind or kind == heading[0]), tables.FLAT)
                grid.start(*heading, keys, lambda i: f'{path} · Key {i+1}')
            require(set(names.values()) == set(keys.values()), tables.FLAT)
            original = {v: i for i, v in keys.items()}
            columns = {i: original[key] for i, key in names.items()}
            aligned = {i: cells[j] for i, j in columns.items() if j in cells}
            require(grid.fields['amount'] in aligned, tables.FLAT)
            if not grid.data(aligned, lambda i: f'{path} · Field {columns[i]+1}'):
                i = grid.fields['amount']
                grid.add('unknown', f'{path} · Field {columns[i]+1}', aligned[i],
                         ' · '.join(v for j, v in aligned.items() if j != i))

    def summary(obj, prefix, nested=False):
        require(obj, tables.FLAT)
        for i, (name, value) in enumerate(obj.items(), 1):
            tables._validate(name)
            path = f'{prefix} · Field {i}'
            if isinstance(value, list):
                key = _NAME(name)
                require(not nested and value and key in ('services', 'charges', 'items', 'lines',
                        'lineitems', 'invoicelines', 'receipts', 'payments'), tables.FLAT)
                flat(((f'{path} · Item {j}', item) for j, item in enumerate(value, 1)),
                     'receipt' if key in ('receipts', 'payments') else 'item')
            elif isinstance(value, dict):
                require(not nested and _NAME(name) in ('statement', 'customerstatement', 'invoice',
                        'summary', 'header', 'accountsummary', 'invoicesummary', 'totals'), tables.FLAT)
                summary(value, path, True)
            else:
                role = _field(name)
                grid.single(role if role in _SINGLE else 'unknown', path, values({name: value})[0], name)

    number, obj = first
    if any(isinstance(value, (list, dict)) for value in obj.values()):
        require(next(records, None) is None, tables.FLAT)
        summary(obj, f'Record {number-1}')
    else:
        def entries():
            yield f'Record {number-1}', obj
            for index, record in records:
                yield f'Record {index-1}', record
        flat(entries())
