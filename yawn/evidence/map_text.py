"""Local, whole-document extraction for reviewed text statements.

A row identifies a span of the original UTF-8 source (after any BOM). Columns
are one-based, inclusive Unicode code points. No amount conversion, matching
by amount, arbitrary substring selection or financial decisions here.
"""
from bisect import bisect_right
from html import unescape
import re

from .map_terms import identifier, qualified

from . import charges, map_terms, meanings, normalize, tables, text_notices, text_review
from .charges import require


_SCOPE = 'Keep one final statement and its account, period and currency together.'
_COORD = 'Use plain UTF-8 text with each value together on a single line.'
_NUMBER = r'[−-]?[0-9][0-9.,]{0,41}'
_UNIT = r'(?:[A-Z]{3}|[$€£¥])'
_VALUE = (rf'(?:(?P<before>{_UNIT})[ ]*)?(?P<amount>{_NUMBER})'
          rf'(?:[ ]*(?P<after>{_UNIT}))?')
_END = re.compile(rf'(?<=[ \t:·|]){_VALUE}$')
_ENTRY = re.compile(rf'(?P<label>[^(),]{{1,120}}) \({_VALUE}\)(?:, +|$)')
_ID = r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}'
_SEP = r'(?: *[:#|—] *#? *| +| *\t *)'
_METADATA = [
    re.compile(expression, re.I) for expression in (
        rf'(?:(?:subject: *)?(?:your )?(?:tax )?(?:invoice|statement|bill)'
        rf'(?: (?:number|no\.?|id|ref(?:erence)?))?){_SEP}(?P<invoice>{_ID})'
        rf'(?: for account (?P<account>{_ID}))?(?: \((?P<currency>[a-z]{{3}})\))?',
        rf'(?P<issuer>[^/]+?) +/ +(?:invoice|statement|bill){_SEP}(?P<invoice>{_ID})',
        r'(?:your )?(?P<period>[0-9]{4}-[0-9]{2}) (?:bill|invoice) from (?P<issuer>.+)',
        rf'(?:customer )?account(?: (?:number|id|no\.?))?{_SEP}(?P<account>{_ID})'
        r'(?: +(?:billing|service) (?:period|month) (?P<period>[0-9-]+))?',
        rf'(?:(?:billing|service|invoice) )?(?:period|month){_SEP}(?P<period>[0-9-]+(?: to [0-9-]+)?)',
        rf'(?:(?:(?:billing|invoice) )?currency(?: code)?|ccy|(?:all )?amounts (?:are )?in)'
        rf'{_SEP}(?P<currency>[a-z]{{3}})',
        r'(?:issuer|issued by|vendor|supplier|from|billed by) *[:\t] *(?P<issuer>.+)',
        r'(?:bill(?:ed)? to|customer) *[:\t] *(?P<bill_to>.+)',
    )
]
_RECEIPT = re.compile(
    rf'(?:payment )?receipt(?: (?:id|number))?{_SEP}(?P<receipt>{_ID})'
    rf'(?: (?:applied to|allocated to|for) invoice{_SEP}(?P<ref>{_ID}))?', re.I)
_PRICED = re.compile(
    r'(?:service|description|activity|item) +(?P<qty>qty|quantity|units) +'
    r'(?P<rate>unit price|unit rate|rate) +(?P<cost>amount|line (?:cost|amount|total)|'
    r'extended (?:amount|price)|billed value)',re.I)
_EXTENSION = re.compile(
    rf'(?P<label>[^0-9]{{1,120}}?) +(?P<qty>{_NUMBER}) +'
    rf'(?P<rate>{_UNIT}?{_NUMBER}) +(?P<cost>{_UNIT}?{_NUMBER})')
_HEADER = re.compile(
    r'(?:product */ *service|description|activity|service(?: description)?|product|details?|'
    r'item(?: description)?|charge description|workload|particulars|resource|offering)'
    r'(?: +| *[|\t] *)(?P<header>(?:(?:line|billed|extended|net|invoiced|service|actual) )?'
    r'(?:amount|charge|cost|total)|billed value|amount billed|charge amount|billed)'
    r'(?: +\(?(?P<currency>[a-z]{3})\)?)?', re.I)
_ITEMS = re.compile(
    r'(?:(?:line |billable |invoiced )?items|services|service detail[s]?|itemized charges|'
    r'charge[s]? details?|current charges|charges|this month we billed you for the following items):?', re.I)
_SUMMARY = re.compile(r'(?:(?:(?:account|statement|invoice|billing) )?summary|account activity|totals):?', re.I)
_TITLE = re.compile(r'(?:(?:monthly|tax|final) )?(?:invoice|bill|statement)', re.I)
_OTHER = re.compile(r'[-=]{3,}|thank you(?: for your business)?!?|thanks for your business!?', re.I)
_LIST = re.compile(r'(?:your )?charges(?: this month)? (?:were|are) ', re.I)
_OPEN = re.compile(
    r'(?:(?:invoice )?dispute(?:d| status)?[ :\t]+(?:yes|true|disputed|open|pending|active)|'
    r'(?:an? )?open dispute covers this invoice|dispute open on the first item|'
    r'(?:the )?customer (?:has disputed|disputes) (?:this (?:bill|invoice)|the first line item))', re.I)
_CLOSED = re.compile(
    r'(?:(?:invoice )?dispute(?:d| status)?[ :\t]+(?:no|false|none|undisputed|resolved|closed)|'
    r'(?:the )?dispute (?:was |has been |is )?(?:closed|resolved|withdrawn)|'
    r'(?:the )?customer (?:has not disputed this (?:bill|invoice)|does not dispute any charge)|'
    r'no charges are disputed|there are no open disputes on this invoice)', re.I)

# Only complete labels can establish an adjustment or a control. Keep e.g.
# "unapplied payment" and "tax included" out of both controls and services.
_LABELS = {
    'total': ('invoice total', 'statement total', 'total billed', 'charges total', 'total charges',
              'current charges', 'new charges', 'total this period', 'total for this period',
              'total new charges', 'invoice total including adjustments', 'grand total', 'total'),
    'subtotal': ('service subtotal', 'services subtotal', 'subtotal', 'charges subtotal'),
    'opening': ('prior balance', 'balance forward', 'balance brought forward', 'opening balance',
                'carried over', 'previous balance', 'beginning balance', 'starting balance'),
    'paid': ('payment', 'payments', 'payment received', 'payments received', 'payment applied',
             'payments applied', 'amount paid', 'we received payments', 'we applied a payment'),
    'invoice_paid': ('payment applied to this invoice', 'payments applied to this invoice',
                     'paid on this invoice', 'amount paid on this invoice'),
    'due': ('due', 'amount due', 'total amount due', 'balance due', 'total due', 'amount payable',
            'remaining balance', 'amount due now', 'due now', 'amount outstanding', 'outstanding amount', 'total payable', 'outstanding balance'),
    'closing': ('closing balance due', 'closing balance', 'ending balance', 'closing account balance'),
    'tax': ('tax', 'taxes', 'sales tax', 'vat', 'gst', 'invoice tax', 'total tax'),
    'credit': ('credit', 'invoice credit', 'service credit', 'credit applied', 'credits applied'),
    'discount': ('discount', 'invoice discount', 'discount applied'),
}
_CONTROL = {name: role for role, names in _LABELS.items() for name in names}
_UNSAFE = re.compile(
    r'\b(?:invoice|statement|bill|supplier|client|account|customer|period|issuer|reference|provider|'
    r'line|number|id|qty|quantity|minutes?|hours?|days?|quota|count|units?|tokens?|requests?|calls count|'
    r'rates?|price|per|list|usage|limit|volume|minimum|maximum|cap|forecast|possible|optional|'
    r'potential|unclear|withheld|offset|unallocated|unapplied|deposits?|arrears|settled|outstanding|'
    r'hold|due|past|prior|previous|old|overdue|outstanding|applied|paid|balance|carried|allocation|'
    r'investigation|holdback|department|payer|liabilit(?:y|ies)|approval|deadline|unrelated|'
    r'unrecogni[sz]ed|deductions?|unexplained|unidentified|withholding|suspense|'
    r'notes?|estimated?|unknown|unverified|included|waived|draft|provisional|pro forma|'
    r'vat|gst|tax\w*|credits?|discounts?|refunds?|adjustments?|subtotal|total|payment[s]?|'
    r'receipts?|reversal|reversed|pending|disput\w*|contested|duplicate|unpaid|debit|cancel\w*)\b', re.I)


def _service(label, currency, *, priced):
    # A second numeric field, status, expression, or scope cannot be hidden
    # inside the description. Retain Unicode names without transliterating.
    return (bool(label) and len(label) <= 120 and label[0].isalpha()
            and label[-1].isalpha() and not any(c.isdigit() for c in label)
            and not qualified(label)
            and (not _UNSAFE.search(label) or (priced and re.fullmatch(
                r'(?:api|metered|model|inference|storage|compute|network) usage|'
                r'(?:compute|gpu|cpu|machine|instance) hours', label, re.I)))
            and not set(label.upper().split()) & charges.SUPPORTED
            and meanings.category(label, currency) == 'charge')


def _identifier(value):
    return identifier('invoice', value)


def _offsets(original, fragment):
    """Reconcile visible text with the static HTML reader, including entities.

    Never locate by searching for a matching amount elsewhere in the row.
    Only accept an unambiguous reconstruction of the whole fragment.
    """
    raw = original[fragment.start:fragment.end]
    if raw == fragment.text:
        return range(fragment.start, fragment.end)
    visible, positions = [], []
    last = 0
    for tag in re.finditer(r'<[^<>]*>|&(?:#\d+|#x[0-9a-fA-F]+|\w+);|\Z', raw):
        chunk = raw[last:tag.start()]
        if chunk.isspace() and raw[last-1:last] == '>' and tag[0].startswith('<'):
            # The static reader collapses whitespace between adjacent tags.
            visible.append(' ')
            positions.append(fragment.start + last)
        else:
            visible.append(chunk)
            positions.extend(range(fragment.start + last, fragment.start + tag.start()))
        token = tag[0]
        replacement = (unescape(token) if token.startswith('&') else
                       '\t' if token.lower() in ('</td>', '</th>') else '')
        visible.append(replacement)
        positions.extend([fragment.start + tag.start()] * len(replacement))
        last = tag.end()
    value = ''.join(visible)
    require(value.strip() == fragment.text, _COORD)
    start = len(value) - len(value.lstrip())
    return positions[start:start + len(fragment.text)]


class _Statement:
    def __init__(self, text):
        self.text = text
        self.starts = [0] + [m.end() for m in re.finditer(r'\r\n?|\n|[\u2028\u2029]', text)]
        self.rows = []
        self.scope = {}
        self.recorded = set()
        self.receipts = set()
        self.units = set()
        self.extension = None
        self.price_columns = False
        self.section = ''
        self.statement = False
        self.title = False

    def emit(self, role, index, value, label='', ref=''):
        require(len(self.rows) < 8192, tables.SIZE)
        start, end = self.positions[index], self.positions[index + len(value) - 1]
        line = bisect_right(self.starts, start)
        require(line == bisect_right(self.starts, end), _COORD)
        if role not in ('context', 'unknown', 'dispute'):
            require(self.text[start:end+1] == value, _COORD)
        col = self.starts[line-1]
        location = f'Line {line} · {start-col+1}–{end-col+1}'
        self.rows.append([role, location, value, label, ref])

    def metadata(self, match, index):
        label = match[0]
        for name, value in match.groupdict().items():
            if not value:
                continue
            if name in ('invoice', 'account'):
                require(_identifier(value), _SCOPE)
                if name == 'invoice':
                    require(not self.section and 'invoice' not in self.scope, _SCOPE)
                    self.statement = bool(re.search(r'\bstatement\b', label, re.I))
            elif name == 'currency':
                require(value in charges.SUPPORTED, _SCOPE)
            elif name == 'period':
                normalize._period({'period': normalize.Cell(value, '', 'period')})
            else:
                require(text_review._identity(name, value) and not _UNSAFE.search(value)
                        and not any(c.isdigit() for c in value), _SCOPE)
            require(self.scope.setdefault(name, value) == value, _SCOPE)
            role = name if name != 'bill_to' and name not in self.recorded else 'context'
            self.emit(role, index + match.start(name), value, label)
            self.recorded.add(name)

    def amount(self, match, index, label, explicit=False):
        value = match['amount']
        for unit in (match['before'], match['after']):
            if unit:
                self.units.add(unit)
        original = label
        numbered = re.match(r'([0-9]{1,8})\. +', label)
        if numbered:
            label = label[numbered.end():]
        ref = ''
        plain = ' '.join(label.lower().split())
        plain = re.sub(r'^(?:the|your) ', '', plain)
        plain = re.sub(r' (?:is|was|of|comes to)$', '', plain)
        role = _CONTROL.get(plain)
        # Whitespace alone can put an amount under Units or Rate.
        require(not role or not self.price_columns or explicit,
                'Separate the totals from the unit prices with a summary heading or label each total with a colon.')
        if role in ('credit', 'discount') and not value.startswith(('-', '−')) and not plain.endswith(' applied'):
            role = 'unknown'
        if original.lower() == 'credit reversal' and not value.startswith(('-', '−')):
            role = 'item'
        if role in ('total', 'subtotal', 'due', 'closing', 'paid', 'invoice_paid', 'opening'):
            self.section = 'summary'
        if receipt := _RECEIPT.fullmatch(label):
            key, ref = receipt['receipt'], receipt['ref'] or ''
            require(_identifier(key) and key.casefold() not in self.receipts and
                    (not ref or _identifier(ref)), 'Check the receipt IDs and invoice references.')
            self.receipts.add(key.casefold())
            role = 'receipt'
        if not role:
            item_area = self.section == 'items' or (not self.section and explicit)
            ambiguous = plain in ('seats', 'licenses', 'calls') and 'header' not in self.recorded
            if not self.extension and item_area and not ambiguous and _service(label, self.scope.get('currency'),
                    priced=bool(re.search(r'amount|cost|charge|billed',self.scope.get('amount_heading','')))):
                role = 'item'
                if numbered:
                    ref = numbered[1]
            else:
                role = 'unknown'
        if role == 'item':
            self.section = 'items'
        if role == 'unknown' and any(k == 'dispute' for k, _ in text_notices.signals(original)):
            ref = 'dispute'
        self.emit(role, index + match.start('amount'), value, original, ref)

    def clause(self, line, index):
        if _ITEMS.fullmatch(line):
            self.section = 'items'
        elif _SUMMARY.fullmatch(line):
            self.price_columns = False
            self.section = 'summary'
        elif _TITLE.fullmatch(line):
            require(not self.title and not self.section, _SCOPE)
            self.title = True
        elif _OTHER.fullmatch(line):
            pass
        elif prices := _PRICED.fullmatch(line):
            columns = ' '.join(line.casefold().split())
            require(self.scope.setdefault('header',columns)==columns, _SCOPE)
            self.extension = prices.groupdict()
            self.price_columns = True
            self.section = 'items'
            self.emit('header' if 'header' not in self.recorded else 'context',
                      index + prices.start('cost'),prices['cost'],line)
            self.recorded.add('header')
            return
        elif header := _HEADER.fullmatch(line):
            self.section = 'items'
            columns = ' '.join(line.casefold().split())
            require(self.scope.setdefault('header', columns) == columns,
                    'Keep one consistent set of service columns on this statement.')
            self.emit('header' if 'header' not in self.recorded else 'context',
                      index + header.start('header'), header['header'], line)
            self.recorded.add('header')
            self.scope['amount_heading'] = header['header'].casefold()
            if code := header['currency']:
                self.units.add(code)
                if 'currency' not in self.recorded:
                    require(code in charges.SUPPORTED, _SCOPE)
                    self.scope['currency'] = code
                    self.recorded.add('currency')
                    self.emit('currency', index + header.start('currency'), code, line)
            return
        elif any(m := pattern.fullmatch(line) for pattern in _METADATA):
            self.metadata(m, index)
            return
        elif match := map_terms.exclusion(line,self.scope.get('invoice'),self.scope.get('currency')):
            self.section = 'summary'
            self.emit('separate', index + match.start('amount'), match['amount'], line)
            return
        elif _CLOSED.fullmatch(line) or map_terms.status(line) == 'undisputed':
            pass
        elif (_OPEN.fullmatch(line) or
              (re.search('disput|contest', line, re.I) and map_terms.status(line) == 'dispute')):
            self.emit('dispute', index, line)
            return
        elif self.extension and self.section=='items' and (entry := _EXTENSION.fullmatch(line)):
            label = entry['label'].strip()
            if not _service(label,self.scope.get('currency'),priced=True):
                self.emit('unknown',index,line)
                return
            for name in ('qty','rate','cost'):
                self.emit('item' if name=='cost' else name,index+entry.start(name),
                          entry[name],label if name=='cost' else self.extension[name])
            return
        elif prefix := _LIST.match(line):
            pos = prefix.end()
            while pos < len(line):
                entry = _ENTRY.match(line, pos)
                if not entry:
                    self.emit('unknown', index + pos, line[pos:])
                    return
                self.amount(entry, index, entry['label'], True)
                pos = entry.end()
            return
        elif match := _END.search(line):
            prefix = line[:match.start()].rstrip(' ')
            label = re.sub(r'(?:[:·|\t]|\.{2,}| at)$', '', prefix).rstrip(' ')
            # A tab is a column boundary, not an explicit label separator
            # when a quantity and price schedule is still active.
            explicit = prefix.rstrip(' \t').endswith(':') if self.price_columns else label != prefix
            self.amount(match, index, label, explicit)
            return
        else:
            # A leading company-like title is only context. Never assign a
            # provider, issuer or other ownership based on capital letters.
            if not ((self.next_title or self.rows) and all(
                    r[0] in ('invoice','currency','account') for r in self.rows)
                    and not _UNSAFE.search(line) and map_terms.company_caption(line)):
                self.emit('unknown', index, line)
                if any(kind == 'dispute' for kind, _ in text_notices.signals(line)):
                    # Preserve a warning on an unsupported line without
                    # turning the note itself into a safe posting.
                    self.rows[-1][4] = 'dispute'
                return
        self.emit('context', index, line)

    def read(self):
        parts = iter(text_notices.fragments(self.text))
        fragment = next(parts, None)
        while fragment:
            after = next(parts, None)
            self.next_title = after and (_TITLE.fullmatch(after.text.strip()) or
                                          _METADATA[0].fullmatch(after.text.strip()))
            line = fragment.text
            require(len(line) <= tables.MAX_LENGTH and not tables.CONTROL.search(line), tables.SIZE)
            self.positions = _offsets(self.text, fragment)
            # Split only at complete clause boundaries. Decimal punctuation
            # inside a number must be passed through unchanged.
            pos = 0
            for separator in re.finditer(r'(?<=\d)\. +(?=[A-Za-z])|; +(?=[A-Za-z])|\Z', line):
                if separator[0].startswith('.') and line[pos:separator.start()].strip().isdigit():
                    continue  # the dot belongs to a numbered line, e.g. "2. Storage"
                piece = line[pos:separator.start()]
                value = piece.strip()
                if len(value) > 1 and value.endswith('.') and not value.endswith('..'):
                    value = value[:-1]
                if value:
                    self.clause(value, pos + len(piece) - len(piece.lstrip()))
                pos = separator.end()
            fragment = after
        require(not (self.statement and self.receipts), 'Request a receipt linked to a numbered invoice.')
        code = self.scope.get('currency')
        require(all(unit == code or code in text_review._SYMBOLS.get(unit, ()) for unit in self.units),
                'Confirm one printed currency for all charges and payments.')
        return self.rows


def parse(raw: bytes):
    """Return candidate rows only for bounded, readable, text-native bills."""
    text = text_notices.decode(raw)
    if not text or not re.search(r'\b(?:invoice|bill|statement)\b', text, re.I):
        return []
    return _Statement(text).read()
