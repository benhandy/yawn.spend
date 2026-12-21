"""Bounded ambiguities on a single, fully numbered invoice table.

A shared invoice number and repeated controls permit an interpretation to
be checked. Neither arithmetic nor an answer establishes account ownership.
"""
from dataclasses import dataclass
from hashlib import sha256
import re

from . import meanings, tables
from .charges import Question, require
from .settlement import Mismatch


def candidate(block, names):
    """No parent, detached summary, second invoice, or implied reference."""
    if (not {'invoice','currency','service','total','due'} <= set(names)
            or not all(names) or len(names) != len(set(names))
            or {'opening','kind'} & set(names)):
        return None
    if 'period' in names:
        i = names.index('period')
        if meanings._name(block.header[i]) == 'billingperiod':
            first = block.rows[0][1][i].strip()
            for index, (_, row) in enumerate(block.rows):
                if not index % 512:
                    tables.checkpoint()
                if row[i].strip() != first:
                    return 'period'
    return None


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
            raise Question('link', self.question,
                           [dict(value=token, label=self.label, detail=preview),
                            dict(value='separate', label='No, keep them separate',
                                 detail='No combined balance will be confirmed')], self.reason)
        result['_evidence'].update(period='user_confirmed', statementPeriod='unknown')
        result['evidence']['confirmations'].append(self.basis)
        result['evidence']['locations'][self.role] = self.source
        result['detail'] = self.note + ' ' + result['detail']
        notes.insert(0, f'{self.source} · {self.note}')


def describe(role, ledger):
    invoice = ledger.scope['invoice'].source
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
