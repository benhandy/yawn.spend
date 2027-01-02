"""Interpret explicit posting columns, including sparse controls.

Only an invoice with its own currency, total and balance can use this reader.
A blank adjustment is absent. A blank identifier is never filled down.
"""
from calendar import month_name
from functools import lru_cache
import re

from . import meanings, tables
from .charges import SUPPORTED, letter, require
from .normalize import Cell, Ledger, SCOPE, TABS, _dimension

_MONTHS = {name.lower() + 'charge' for name in month_name if name}
_ROLES = {'fiscaldocumentreference':'invoice', 'denomination':'currency',
          'workstream':'service', 'extendedservicecharge':'amount',
          'grossinvoiced':'total', 'unsettledbalance':'due',
          'costcenter':'cost_center', 'costcentre':'cost_center',
          'allocatedcharge':'allocated', 'netamount':'net', 'vat':'tax',
          'taxamount':'tax', 'subtotal':'subtotal', 'creditamount':'credit_amount',
          'paymentamount':'invoice_paid', 'discountamount':'line_discount',
          'meter':'meter', 'billedamount':'amount', 'listprice':'list_price'}
_ALLOW = SCOPE | {'total','due','line_id','amount','service','cost_center','team',
                  'project','department','status','disputed','included'}
_FIELDS = {'credit_amount','tax','subtotal','invoice_paid','line_discount'}
_METER = {'meter','quantity_tokens','quantity_requests','list_price'}
_CHECK = 'Check the adjustment columns and include the original itemized invoice.'


def read(block, structured):
    labels = tuple(map(meanings._name, block.header))
    if not any((k in _ROLES and k != 'billedamount') or k in _MONTHS for k in labels):
        return None
    names = [_ROLES.get(k, k if k in _MONTHS else r)
             for k,r in zip(labels, meanings.roles(block.header))]
    roles = set(names)
    if 'kind' in roles:
        return None  # Typed item registers have their own classification checks.
    if not {'invoice','currency','total','due'} <= roles:
        return None
    months = roles & _MONTHS
    if not (months or roles & {'net','allocated','meter','amount'}):
        return None
    require(len(roles) == len(names) and roles <= _ALLOW | _FIELDS | _METER | months | {'net','allocated'},
            'Check the additional columns before combining these amounts.')
    require(structured or not block.title or meanings._name(block.title) in TABS or
            re.fullmatch(r'Sheet ?[0-9]+',block.title,re.I), _CHECK)
    require(sum(k in roles for k in ('amount','allocated','net')) + bool(months) == 1, _CHECK)
    if roles & _METER:
        require(_METER <= roles and 'billedamount' in labels and
                not roles - (_METER | SCOPE | {'total','due','amount','line_id'}), _CHECK)
    if months:
        require(len(block.rows)==1 and roles <= SCOPE | months | {'total','due'}, _CHECK)
    if 'allocated' in roles:
        require('cost_center' in roles and 'project' in roles and 'service' not in roles, _CHECK)
    if 'net' in roles:
        require({'tax','service'} <= roles, _CHECK)
    if 'line_discount' in roles:
        require({'line_id','amount'} <= roles and not roles & {'credit_amount','tax','subtotal'}, _CHECK)
    ledger = Ledger()
    dimension = lru_cache(maxsize=128)(_dimension)
    ids, used = set(), set()
    for i,(number,cells) in enumerate(block.rows):
        if i % 128 == 0:
            tables.checkpoint()
        loc = f'Record {number-1}' if structured else f'Sheet {block.sheet} · row {number}'
        require(len(cells)==len(names), _CHECK)
        row = {k:Cell(v.strip(), f'{loc} · column {letter(j)}', labels[j])
               for j,(k,v) in enumerate(zip(names,cells)) if v.strip()}
        require(roles - row.keys() <= _FIELDS | {'total','due','amount'}, f'{loc}. {_CHECK}')
        if 'cost_center' in row:
            require(dimension('cost_center',row['cost_center'].text), _CHECK)
        if 'line_id' in row:
            identity = row['line_id'].text.casefold()
            require(identity not in ids, f'{loc}. A line identifier repeats.')
            ids.add(identity)
        if months:
            ledger.record(row, dimension)
            for name in sorted(months):
                source = row[name].source
                ledger.lines.append(dict(service=Cell(name[:-6],source,name), amount=row[name]))
            continue
        if 'allocated' in row:
            row['amount'] = row.pop('allocated')
            row['service'] = Cell('Project services', row['project'].source, 'allocatedcharge')
        if 'meter' in row:
            row['service'] = row.pop('meter')
        if 'net' in row:
            row['amount'] = row.pop('net')
        if 'credit_amount' in row and 'amount' not in row and 'service' in row:
            require(meanings.category(row['service'].text,row['currency'].text)=='credit', _CHECK)
            row['amount'] = row.pop('credit_amount')
            used.add('signed')
        # A single summary adjustment may be beside a charge or on a row
        # of its own. Repeated per-line adjustments need a distinct basis.
        controls = row.keys() & {'invoice_paid','tax','subtotal','credit_amount'}
        require(not used & controls and not {'signed','credit_amount'} <= used | controls, _CHECK)
        used.update(controls)
        ledger.record(row, dimension)
        if 'amount' not in row:
            require(row.keys() <= SCOPE | controls | {'total','due'} and
                    bool(controls or row.keys() & {'total','due'}), _CHECK)
            continue
        require('line_discount' not in roles or 'line_discount' in row, _CHECK)
        if 'service' not in row:
            require(row['amount'].heading in ('chargeamount','lineamount','linecharge','linecost'), _CHECK)
            row['service'] = Cell('Services',row['amount'].source,row['amount'].heading)
        ledger.lines.append(row)
    require(ledger.lines and ledger.scope['currency'].text in SUPPORTED and
            {'billed','payable'} <= ledger.controls.keys(), _CHECK)
    require((roles & _FIELDS - {'line_discount'}) <= used | ({'credit_amount'} if 'signed' in used else set()), _CHECK)
    return ledger
