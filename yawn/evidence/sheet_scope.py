"""Confirm a workbook's invoice scope from physical cells before combining tabs."""
from dataclasses import dataclass
from datetime import date
import re

from . import charges, map_grid, map_terms, normalize, remittance, row_recovery, teach
from .charges import require
from .teach_source import Cell


_TAB = re.compile(r'Sheet [1-9][0-9]*')
_TAB_WORDS = frozenset(
    'account accounting accounts activity advice allocation allocations amount '
    'balance bill billing charge charges cost costs cover data detail details export finance financial '
    'header invoice item itemized items ledger line lines operations overview payable payment payments '
    'posting postings receipt receipts records register remittance remittances rollup rows schedule '
    'service services settlement statement summary tab table tax total totals usage work and'.split()
)
_COORDINATE = re.compile(r'(Sheet [1-9][0-9]*) · [A-Z]{1,3}([1-9][0-9]*)')
_INLINE_IDENTITY = re.compile(r'([A-Za-z .#_-]{2,40}): *([A-Za-z0-9_.-]{1,96})')
_IDENTITIES = {'invoice', 'currency', 'account', 'period', 'issuer', 'bill_to', 'date', 'reference'}
_INLINE_ROLES = {'invoice', 'currency', 'account', 'date', 'period'}
_STATUS_HEADINGS = {'status', 'billingstatus', 'invoicestatus', 'receiptstatus', 'paymentstatus',
                    'allocationstatus', 'remittancestatus'}
_PAYMENT_STATUS = {'receiptstatus', 'paymentstatus', 'allocationstatus', 'remittancestatus'}
REPEATED_CONTROLS = {'total', 'subtotal', 'due', 'closing'}
_INVOICE_NOTICES = {
    'invoice not disputed': 'context', 'no dispute reported': 'context',
    'invoice disputed': 'dispute', 'open dispute': 'dispute',
}
_LABELS = {'invoice': 'invoice numbers', 'currency': 'currencies', 'account': 'account numbers',
           'period': 'billing periods', 'issuer': 'issuers', 'bill_to': 'billed customers',
           'date': 'invoice dates', 'reference': 'order references', 'status': 'invoice statuses',
           'finality': 'invoice statuses'}


def _sheet(source):
    if match := _COORDINATE.fullmatch(source):
        return match[1]
    return None


@dataclass(frozen=True)
class _Fact:
    label: str
    cell: Cell
    value: str

    def view(self, role):
        value = self.cell.text if role in {'status', 'finality'} else self.value
        return dict(role=role, label=self.label, source=self.cell.source, value=value)


def _neutral_title(title):
    if re.fullmatch(r'(?:sheet|tab) ?[1-9][0-9]?', title, re.I):
        return True
    words = re.split(r'[-_ /&]+', title.strip().casefold())
    return 1 <= len(words) <= 5 and 'and' not in (words[0], words[-1]) and set(words) <= _TAB_WORDS


def _identity(fact, role):
    value = fact.value
    if role == 'currency':
        return value in charges.SUPPORTED
    if role in ('date', 'period'):
        try:
            if role == 'date':
                return date.fromisoformat(value).isoformat() == value
            return bool(normalize._period({'period': Cell(value, fact.cell.source)}))
        except ValueError:
            return False
    return (map_terms.identifier(role, value) and not map_terms.qualified(value)
            and not teach._RESTRICTION.search(charges.key(value)))


def _compatible(previous, current, role):
    values = f'{previous.value} and {current.value}. ' if role in {'invoice', 'currency'} else ''
    require(previous.value == current.value,
            f'{previous.cell.source} and {current.cell.source} show different {_LABELS[role]}. '
            f'{values}Ask the issuer which sheets belong to this invoice.')


def _pair_facts(rows, field):
    for row in rows:
        label, *values = row.values()
        name = map_grid._NAME(label.text)
        role = field(label.text)
        if len(values) == 1 and role in _IDENTITIES:
            yield role, _Fact(label.text, values[0], values[0].text)
        elif len(values) == 1 and (state := teach.invoice_status(label.text, values[0].text)):
            require(state == 'final',
                    f'{values[0].source}. Ask the issuer for a final invoice with a clear document status.')
            yield 'finality', _Fact(label.text, values[0], state)
        elif len(values) == 1 and (role == 'status' or name in _STATUS_HEADINGS):
            value = values[0]
            require(name not in _PAYMENT_STATUS,
                    f'{value.source}. Ask for one applied allocation showing the receipt and its status together.')
            state = map_grid._status(value.text, role == 'status')
            require(state != 'unknown' and ' '.join(value.text.casefold().split()).rstrip('.')
                    not in {'unknown', 'not disclosed'},
                    f'{value.source}. Ask the issuer to clarify the status of this invoice.')
            yield 'status', _Fact(label.text, value, state)
        elif not values:
            if identity := _INLINE_IDENTITY.fullmatch(label.text):
                if (role := field(identity[1])) in _INLINE_ROLES:
                    yield role, _Fact(identity[1], label, identity[2])
            notice = ' '.join(label.text.casefold().split()).rstrip('.')
            if (state := _INVOICE_NOTICES.get(notice) or teach.notice(label.text)) != 'unknown':
                yield 'status', _Fact(label.text, label, state)


def _receipt_field(name, field):
    role = remittance._DETACHED_HEADINGS.get(map_grid._NAME(name))
    return 'invoice' if role == 'reference' else role or field(name)


def _receipt_row(rows, field):
    found = None
    for index, row in enumerate(rows):
        headings = {column: cell.text for column, cell in row.items()}
        columns = {_receipt_field(name, field): column for column, name in headings.items()}
        if not {'invoice', 'receipt'} <= columns.keys():
            continue
        source = next(iter(row.values())).source
        require(found is None, f'{source}. Ask for one applied allocation for this invoice.')
        require(len(columns) == len(headings) and columns.keys() <= {
            'invoice', 'receipt', 'allocated', 'amount', 'currency', 'status', 'date'},
                f'{source}. Ask for one receipt row showing the invoice number, currency and applied amount.')
        require('allocated' in columns and 'amount' not in columns,
                f'{source}. Ask for the amount applied to this invoice. A receipt total cannot show the allocation.')
        records = rows[index + 1: index + 3]
        require(records and records[0].keys() == row.keys() and
                int(_COORDINATE.fullmatch(next(iter(records[0].values())).source)[2])
                == int(_COORDINATE.fullmatch(source)[2]) + 1,
                f'{source}. Ask for the complete applied allocation on one receipt row.')
        require(len(records) == 1 or records[1].keys() != row.keys(),
                f'{source}. More than one receipt row. Ask which amount applies to this invoice.')
        fields = dict(columns)
        fields['amount'] = fields.pop('allocated')
        found = {role: _Fact(headings[column], records[0][column], records[0][column].text)
                 for role, column in fields.items()}
        receipt = found['receipt']
        require(teach.receipt_id(receipt.value), f'{receipt.cell.source}. Ask for a complete receipt ID.')
        if status := found.get('status'):
            issue = remittance._detached_status(status.value, True)
            require(not issue, f'{status.cell.source}. {issue}')
        if payment_date := found.get('date'):
            require(_identity(payment_date, 'date'), f'{payment_date.cell.source}. Use YYYY-MM-DD for the payment date.')
        found = (row, records[0], found)
    return found


def _compare_controls(rows, field, currency, controls):
    # A clearly different printed value blocks the link before asking about it.
    # A potential locale tie remains for the regular number-format checks.
    from .mapping import _printed_money

    local = set()
    for row in rows:
        if len(row) != 2:
            continue
        label, value = row.values()
        role = field(label.text) or row_recovery.role(label.text)
        if role not in REPEATED_CONTROLS:
            continue
        readings = set(remittance._detached_values(_printed_money(value.text, currency), currency).values())
        if not readings:
            continue
        require(role not in local, f'{value.source}. Ask for one printed {label.text.lower()} on this worksheet.')
        local.add(role)
        original, previous = controls.get(role, (value.source, readings))
        common = readings & previous
        require(common, f'{value.source}. The printed {label.text.lower()} differs from {original}. '
                        'Ask for one consistent invoice.')
        controls[role] = original, common


class SheetScope:
    """Require the same printed invoice and currency on every nonempty worksheet."""

    def __init__(self, pages, field):
        self.witnesses = []
        self.applied_receipts = {}
        self.registers = set()
        self.register_rows = {}
        self._identities = set()
        shared = {}
        controls = {}
        for page in pages:
            if not page:
                continue
            title, *rows = page
            tab = next(iter(title.values()))
            require(len(title) == 1 and _TAB.fullmatch(tab.source) and
                    all(_sheet(cell.source) == tab.source for row in rows for cell in row.values()),
                    'Reopen the workbook with its original worksheet coordinates.')
            if not rows:
                continue
            facts = {}
            for role, fact in _pair_facts(rows, field):
                self._validate(role, fact)
                if previous := facts.get(role):
                    _compatible(previous, fact, role)
                    require(role == 'status', f'{fact.cell.source}. Ask for one printed value for this worksheet.')
                facts[role] = fact
            register = _receipt_row(rows, field)
            if register:
                header, record, receipt = register
                for role in ('invoice', 'currency'):
                    if fact := receipt.get(role):
                        self._validate(role, fact)
                        _compatible(facts.setdefault(role, fact), fact, role)
            for role in ('invoice', 'currency'):
                require(role in facts,
                        f'{tab.source}. Ask for the invoice number and currency on this worksheet. '
                        f'The {role if role == "currency" else "invoice number"} is missing.')
            for role, fact in facts.items():
                _compatible(shared.setdefault(role, fact), fact, role)
            invoice, currency = facts['invoice'].value, facts['currency'].value
            require(_neutral_title(tab.text) or tab.text in (invoice, f'{invoice} {currency}'),
                    f'{tab.source}. Check whether the worksheet name limits how those entries can be used.')
            _compare_controls(rows, field, currency, controls)
            witness = self._view(tab, facts)
            self.witnesses.append(witness)
            if register:
                amount = receipt['amount']
                identifier = receipt['receipt']
                require(not self.applied_receipts,
                        f'{amount.cell.source}. More than one sheet shows an allocation. Ask for one applied receipt.')
                self.applied_receipts[amount.cell.source] = dict(
                    witness, receipt=identifier.value, receiptSource=identifier.cell.source,
                    amount=amount.value, amountSource=amount.cell.source, amountHeading=amount.label)
                self.registers.add(next(iter(header.values())).source)
                self.register_rows[next(iter(record.values())).source] = receipt

    @staticmethod
    def _view(tab, facts):
        return dict(sheet=tab.text, source=tab.source,
                    invoice=facts['invoice'].value, invoiceSource=facts['invoice'].cell.source,
                    currency=facts['currency'].value, currencySource=facts['currency'].cell.source,
                    facts=[fact.view(role) for role, fact in facts.items()])

    def _validate(self, role, fact):
        if role in _IDENTITIES:
            require(_identity(fact, role), f'{fact.cell.source}. Ask for valid {_LABELS[role]} on this sheet.')
            self._identities.add((role, fact.cell.source, fact.value))

    def identity_repeat(self, role, cell):
        return len(self.witnesses) > 1 and (role, cell.source, cell.text) in self._identities

    @staticmethod
    def same_sheet(source, other_source):
        sheet = _sheet(source)
        return sheet is not None and sheet == _sheet(other_source)


def legacy_account_statement(pages):
    """Keep the established account balance and separately indexed receipt workflow."""
    tabs = [page[1:] for page in pages if len(page) > 1]
    if len(tabs) != 3:
        return False
    identities = {'invoice', 'currency'}
    summary = []
    registers = []
    for tab in tabs:
        paired = {teach.field(next(iter(row.values())).text) for row in tab if len(row) == 2}
        if paired & identities:
            if not identities | {'opening', 'total', 'due'} <= paired:
                return False
            summary.append(tab)
            continue
        for index, row in enumerate(tab):
            headings = tuple(map_grid._NAME(cell.text) for cell in row.values())
            if headings != ('invoicenumber', 'receiptid', 'paymentapplied'):
                continue
            records = tab[index+1:]
            if len(records) >= 2 and all(record.keys() == row.keys() for record in records):
                registers.append(records)
    if len(summary) != 1 or len(registers) != 1:
        return False
    invoice = next(list(row.values())[1].text for row in summary[0] if len(row) == 2
                   and teach.field(next(iter(row.values())).text) == 'invoice')
    refs = [next(iter(row.values())).text for row in registers[0]]
    return refs.count(invoice) == 1 and len({charges.key(ref) for ref in refs}) == len(refs)


def printed_roles(rows, field):
    roles = {field(values[0]) for _, values in rows if len(values) == 2 and all(values)}
    if 'internal' in roles:
        roles.add('invoice')
    return roles
