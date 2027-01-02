"""Exact invoice facts and a request-local index of their presentation.

Readers retain private identifiers. Only locations, exact decimal strings,
financial roles and the scope of each assertion cross the preview boundary.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import re
from typing import Literal

from .ingest import display


@dataclass(frozen=True, slots=True)
class Money:
    value: int
    currency: str

    def export(self):
        return dict(amount=display(self.value), currency=self.currency)


@dataclass(frozen=True, slots=True)
class Fact:
    role: str
    money: Money
    source: str
    status: Literal['reported','calculated','reconciled','unexplained']
    basis: str

    def export(self):
        return dict(**self.money.export(), role=self.role, source=self.source,
                    status=self.status, basis=self.basis)


def invoice(ledger, doc, fields, values, gap, confirmed_scale):
    """Called only after the shared settlement check. Never calculate a new bill here."""
    code = fields['currency'][0]
    total, prior, paid, due, rows, _, _, adjustments = values[:8]
    observed = []

    def add(role, amount, source, status, basis):
        observed.append(Fact(role,Money(amount,code),source,status,basis).export())

    location = doc.lines[0]['amount'][1]
    add('items', sum(row[2] for row in rows), location, 'calculated', 'sum of signed line amounts')
    if 'charges_subtotal' in ledger.controls:
        add('service subtotal', total, fields['subtotal'][1], 'reconciled', 'sum of service lines')
    if 'billed' in fields:
        add('invoice', total, fields['billed'][1], 'reconciled', 'items and stated adjustments')
    for role, amount in adjustments.items():
        if role != 'billed':
            basis = 'included in invoice arithmetic'
            status = 'reported'
            if role == 'discount' and 'line_discount' in ledger.lines[0]:
                status, basis = 'calculated', 'sum of line discounts'
            if role == 'promotion' and 'deduction' in ledger.controls:
                status, basis = 'calculated', 'positive credit applied as a negative adjustment'
            add('credit' if role=='promotion' else role, amount, fields[role][1], status, basis)
    if prior is not None:
        add('opening', prior, fields['prior'][1], 'reported', 'account balance brought forward')
    if paid is not None:
        derived = ledger.receipts and not {'invoice_payment','paid'} & ledger.controls.keys()
        status = 'calculated' if derived else 'reported'
        add('payments', paid, (fields.get('paid') or fields['invoice_payment'])[1],
            'reconciled' if due is not None else status,
            'sum of identified receipts' if derived else 'payment applied once')
    if due is not None:
        add('balance', due, fields['payable'][1], 'reported' if gap else 'reconciled',
            'printed only' if gap else 'checked against this statement')
    if gap:
        add('difference', abs(total-due), fields['payable'][1], 'unexplained',
            'absolute difference from charges, no payment inferred')
    return dict(scope='selected invoice', facts=observed,
                locations={role:cell.source for role,cell in ledger.scope.items()},
                witnesses={k:ledger.witnesses(k) for k in ledger.controls},
                confirmations=[name for name,condition in (
                    ('decimal convention',confirmed_scale),('invoice link',ledger.link),
                    ('payment link',ledger.unlinked_payment)) if condition])


# Capture exact inputs *before* rendering. Bind only occurrences in the final
# response. This drops speculative alternatives and unselected invoice values.
_registry = ContextVar('invoice_amounts', default=None)
_MARK = re.compile(r'(?<![A-Za-z])−?(?:\$|[A-Z]{3} )−?\d[\d,]*(?:\.\d+)?')


@contextmanager
def capture():
    amounts = {}
    token = _registry.set(amounts)
    try:
        yield amounts
    finally:
        _registry.reset(token)


def render(amount, code, text):
    registry = _registry.get()
    if registry is not None:
        registry[text] = Money(amount,code)
    return text


def bind(view, amounts):
    """Give auditors a path to monetary prose, including rejected previews."""
    if not amounts:
        return
    claims = []

    def walk(obj, path):
        if isinstance(obj,dict):
            for k,v in obj.items():
                if k not in ('trust','evidence','value'):
                    walk(v, path + '/' + k)
        elif isinstance(obj,list):
            for i,v in enumerate(obj):
                walk(v, f'{path}/{i}')
        elif isinstance(obj,str):
            for match in _MARK.finditer(obj):
                label = match[0].rstrip(',')
                money = amounts.get(label)
                if money is not None:
                    mode = ('conditional' if '/question/' in path else
                            'discrepancy' if view['trust']['state']=='discrepancy' else
                            'explanation')
                    claims.append(dict(**money.export(), path=path, offset=match.start(), mode=mode))
    walk(view,'')
    if claims:
        view['assertions'] = claims
