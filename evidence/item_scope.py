"""Bounded ambiguities on a single, fully numbered invoice table.

A shared invoice number and repeated controls permit an interpretation to
be checked. Neither arithmetic nor an answer establishes account ownership.
"""
from dataclasses import dataclass
from hashlib import sha256
import re

from . import meanings, settlement, tables
from .charges import Question, key, require
from .settlement import Mismatch


def candidate(block, names):
    """No parent, detached summary, second invoice, or implied reference."""
    if (not {'invoice','currency','service','total','due'} <= set(names)
            or not all(names) or len(names) != len(set(names))
            or {'opening','kind'} & set(names)):
        return None

    def varied(name, heading):
        if name not in names:
            return False
        i = names.index(name)
        if meanings._name(block.header[i]) != heading:
            return False
        first = block.rows[0][1][i].strip()
        for index, (_, row) in enumerate(block.rows):
            if not index % 512:
                tables.checkpoint()
            if row[i].strip() != first:
                return True
        return False

    month = varied('period', 'billingperiod')
    provider = varied('issuer', 'provider')
    if not (month or provider):
        return None
    i = names.index('invoice')
    reference = block.rows[0][1][i]
    if not reference.strip():
        return None
    for index, (_, row) in enumerate(block.rows):
        if not index % 512:
            tables.checkpoint()
        if row[i] != reference:
            return None
    if provider and month:
        raise Mismatch('issuer', 'Request a consolidated bill showing the issuer and service dates for every provider.')
    return 'provider' if provider else 'period'


def _months(ledger):
    # A month per item could specify service coverage. A statement-level
    # billing month, a second date field or a mixed format is not this case.
    months = {}
    for i, line in enumerate(ledger.lines):
        if not i % 512:
            tables.checkpoint()
        cell = line['period']
        require(re.fullmatch('[0-9]{4}-[0-9]{2}', cell.text),
                f'{cell.source}. Ask for the service dates and statement date separately.')
        months.setdefault(cell.text, cell.source)
        require(len(months) <= 12, 'Ask for an itemized statement showing which service months it covers.')
    return months


@dataclass(frozen=True, slots=True)
class Scope:
    role: str
    source: str
    question: str
    reason: str
    label: str
    separate: str
    basis: str
    note: str

    def confirm(self, raw, choices, result, notes):
        """Release the checked preview only after a source-bound interpretation."""
        if not result['reconciled']:
            raise Mismatch('payable', 'The charges do not explain the printed balance. Request the payment history.')
        require(choices.get('link') != 'separate', self.separate)
        digest = sha256(raw)
        digest.update(b'\0item-scope-v1\0' + self.role.encode() + b'\0' + choices.get('numbers','').encode())
        token = digest.hexdigest()
        if choices.get('link') != token:
            preview = result['title'] + ' due if linked'
            if result['contested']:
                preview += ' · Disputed item included'
            question = self.question
            if self.role == 'provider' and 'payment' in result['normalized']:
                paid = settlement._number(tables.Numeric(result['normalized']['payment']), 'dot')
                amount = settlement._show(paid, result['currency'])
                question = f'Does one issuer list all these providers and the {amount} payment on this invoice?'
            raise Question('link', question,
                           [dict(value=token, label=self.label, detail=preview),
                            dict(value='separate', label='No, keep them separate',
                                 detail='No combined balance will be confirmed')], self.reason)
        if self.role == 'period':
            result['_evidence'].update(period='user_confirmed', statementPeriod='unknown')
        else:
            result['_evidence'].update(providerScope='user_confirmed', issuer='unknown')
            if 'payment' in result['normalized']:
                result['_evidence']['paymentScope'] = 'user_confirmed'
        result['evidence']['confirmations'].append(self.basis)
        result['evidence']['locations'][self.role] = self.source
        result['detail'] = self.note + ' ' + result['detail']
        notes.insert(0, f'{self.source} · {self.note}')


def describe(role, ledger):
    invoice = ledger.scope['invoice'].source
    if role == 'provider':
        first = ledger.lines[0]['provider']
        second = None
        for i, row in enumerate(ledger.lines):
            if not i % 512:
                tables.checkpoint()
            cell = row['provider']
            require(not re.search(r'issuer|issuedby|invoice|billedby|supplierid|payee', key(cell.text)),
                    f'{cell.source}. Request a shared issuer or separate statements.')
            if second is None and cell.text != first.text:
                second = cell
        require(second, 'Check the provider name for each service.')
        reason = (f'The providers at {first.source} and {second.source} differ. '
                  f'The invoice number at {invoice} repeats.')
        if 'paid' in ledger.controls or 'invoice_payment' in ledger.controls:
            require(sum(ledger.witnesses(k) for k in ('paid','invoice_payment') if k in ledger.controls) == 1,
                    'Ask for one payment total applied to this invoice or a numbered receipt for each payment.')
            payment = (ledger.controls.get('paid') or ledger.controls['invoice_payment'])[0]
            reason += f' Check the payment at {payment.source} against the issuer’s statement.'
        return Scope(role, first.source,
                     'Does one issuer list all these providers on this invoice?',
                     reason, 'Yes, the issuer’s statement confirms this',
                     'Items kept separate. Request a consolidated invoice or a statement from each issuer.',
                     'scope of the consolidated invoice',
                     'You confirmed one consolidated bill. Issuer identity and bank activity remain unverified.')
    months = _months(ledger)
    locations = tuple(months.values())
    labels = list(months)
    examples = (f'{labels[0]} at {locations[0]} and {labels[1]} at {locations[1]}' +
                (f' plus {len(labels)-2} other months' if len(labels) > 2 else ''))
    return Scope(role, locations[0],
                 'Are these service months on one invoice?',
                 f'{examples}. The invoice number at {invoice} repeats. Check the service dates on the original bill.',
                 'Yes, each month describes its item',
                 'Months kept separate. Request a statement showing the service dates for each charge.',
                 'service months',
                 'You identified the months as service dates. The statement period is unknown.')
