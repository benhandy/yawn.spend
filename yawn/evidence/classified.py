"""One itemized invoice with explicit line categories and separately printed controls.

Adapters preserve source positions. Classification proposes roles, never amounts.
Only settlement.py can return a checked balance.
"""
import re
import unicodedata

from . import folio, tables
from .charges import SUPPORTED, require

IDENTITY = {'issuer', 'customer', 'invoice', 'internal', 'account', 'currency',
            'period', 'issued', 'due_date'}
_EXTRA = folio._aliases(
    account='customernumber customerid clientnumber',
    period='billingperiod billingcycle invoicemonth',
    subtotal='subtotalbeforetax pretaxsubtotal netsubtotal subtotalexcludingtax',
    billed='totalcharges currentcharges totalincludingtax grandtotal totalinvoiced totalcurrentcharges',
    invoice_payment='paymentappliedtothisinvoice paymentsappliedtothisinvoice paidonthisinvoice',
    applied='prepaymentapplied prepaidbalanceapplied',
    invoice_credit='creditappliedtothisinvoice creditsappliedtothisinvoice',
    account_credit='creditappliedtoaccount creditsappliedtoaccount')
_ALLOWED = IDENTITY | {'subtotal', 'billed', 'prior', 'paid', 'payable', 'tax',
                       'invoice_payment', 'account_credit', 'invoice_credit', 'expected'}
_COLUMNS = folio._aliases(
    description='description itemdescription usagedescription servicedescription service servicename '
                'productname product details planoradjustment chargedescription offering workload linedescription',
    qty='quantity units qty usagequantity count volume billableunits seatsorunits quantitybilled '
        'consumed unitsconsumed quantityused usageunits',
    rate='unitprice rate price unitcost priceperunit unitrate listprice effectiverate rateperunit '
         'unitcharge unitratecharged',
    amount='amount linetotal extendedprice cost netamount value total lineamount charge billedamount '
           'extendedamount totalcost extension',
    category='category type chargetype meter class group kind billingcategory servicetype family '
             'linecategory itemtype linetype',
    allocation='project department costcenter costcentre workspace owner team region allocation '
               'tenant subscription businessunit',
    line='lineid lineitemid linenumber transactionid chargeid',
    asset='item sku resourceid code reference partnumber row id productcode',
    status='status review notes comment disputestatus memo flag audit exception remarks '
           'dispute billingstatus',
    basis='ratebasis pricebasis')
_REQUIRED = {'description', 'qty', 'rate', 'amount', 'category'}
_KINDS = folio._aliases(charge='charge service subscription usage consumption fee license recurring',
                        tax='tax salestax vat gst', credit='discount credit refund rebate')
_INCLUDED = {'disputed in full (included in total)', 'disputed (included in total)',
             'disputed, included in amount due', 'disputed and included in total'}
_SCHEMA = 'Keep one set of named item columns. Include quantity, price, amount and charge type.'
_OWNER = 'Keep one invoice and currency together with its own totals and payments.'


def control(label):
    role = _EXTRA.get(folio.key(label)) or folio.field(label)
    return role if role in _ALLOWED or role == 'applied' else ''


def roles(labels):
    return [_COLUMNS.get(folio.key(v), '') for v in labels]


def candidate(labels):
    # Flat registers repeat ownership columns on each line. Their signed
    # payment rows and completeness rules belong to the register reader.
    return (5 <= len(labels) <= tables.MAX_COLUMNS and _REQUIRED <= set(roles(labels))
            and not any(control(v) in {'invoice', 'internal', 'currency'} for v in labels))


_INACTIVE = re.compile(r'\b(?:draft|void(?:ed)?|cancelled|canceled|reversed|superseded|'
                       r'partial|missing|page|estimate|provisional|pro forma)\b', re.I)
_ACCOUNT = re.compile(r'\b(?:receipt|prior|previous|overdue|past due|paid|carry forward|'
                      r'opening|closing|reversal|deposit|payment|outstanding|invoice)\b', re.I)
_TAX = re.compile(r'\b(?:tax|vat|gst|hst)\b', re.I)


def _controls(doc, fields):
    seen = set()
    keys = set()
    for label, value, loc in fields:
        role = control(label)
        unique = role not in seen or role in ('internal', 'invoice')
        require(role and value.strip() and unique, f'{loc}. {_OWNER}')
        if role in IDENTITY:
            require(not _INACTIVE.search(value), f'{loc}. Supply one complete, final invoice.')
        if role == 'period':
            require(re.fullmatch(r'[0-9]{4}-(?:0[1-9]|1[0-2])', value.strip()),
                    f'{loc}. Use a monthly billing period such as 2026-01.')
        seen.add(role)
        keys.add(folio.key(label))
    require({'invoice', 'internal'} & seen and 'currency' in seen, _OWNER)
    explicit = {'invoice', 'invoicenumber', 'invoiceno', 'invoiceid', 'taxinvoice',
                'taxinvoiceno', 'internalinvoiceid'}
    require('prior' in seen or all(folio.key(label) in explicit for label, _, _ in fields
                                  if control(label) in ('invoice', 'internal')),
            'Identify the invoice or supply the account opening balance.')
    require('closingbalance' not in keys or 'prior' in seen,
            'An account closing balance needs opening history.')
    # In an isolated invoice summary, compare the printed total, recorded
    # payment and remaining due. This does not establish account history.
    invoice_summary = ({'issuer', 'account', 'period', 'billed', 'payable'} <= seen
                       and 'prior' not in seen and 'closingbalance' not in keys)
    for label, value, loc in fields:
        role = control(label)
        if role == 'applied':
            require(invoice_summary, 'Identify the invoice covered by this prepayment.')
            role = 'invoice_payment'
        elif role == 'paid' and invoice_summary and folio.key(label) in {
                'paymentsreceived', 'paymentreceived', 'paidtodate'}:
            role = 'invoice_payment'
        if role == 'invoice_payment':
            require('closingbalance' not in keys, _OWNER)
        doc.fields.append((role, value.strip(), loc))
    code = next(v.strip() for k, v, _ in fields if control(k) == 'currency')
    for line in doc.lines:
        tables.checkpoint()
        text, loc = line['description']
        for token in re.findall(r'[A-Z]+', unicodedata.normalize('NFKC', text).upper()):
            require(token not in SUPPORTED or token == code, f'{loc}. Check the item currency.')
    require(not ('tax' in seen and any(r['kind'][0] == 'tax' for r in doc.lines)),
            'Tax appears in both the items and the summary. Ask which amount is already included.')


def build(fields, headers, rows):
    schema = roles(headers)
    require(_REQUIRED <= set(schema) and all(schema) and len(schema) == len(set(schema)), _SCHEMA)
    doc = folio.Document(classified=True, status_column='status' in schema)
    for cells in rows:
        tables.checkpoint()
        require(len(cells) == len(schema), _SCHEMA)
        row = {k: (value.strip(), loc) for k, (value, loc) in zip(schema, cells)}
        for k, (value, loc) in row.items():
            require(value or k == 'status', f'{loc}. Supply this item field.')
            if k in ('line', 'asset', 'allocation'):
                require(not (_INACTIVE.search(value) or re.search(
                    r'disput|contest|exclud|reversal|refund|payment|credited|unpaid', value, re.I)),
                    f'{loc}. Put item status and adjustments in their own fields.')
        value, loc = row.pop('category')
        kind = _KINDS.get(folio.key(value))
        require(kind, f'{loc}. Identify this row as a charge, tax or credit.')
        row['kind'] = kind, loc
        text = unicodedata.normalize('NFKC', row['description'][0])
        require(not re.search(r'exclud|not[ -]*(?:billable|charged|included)|non[ -]*billable|'
                              r'account|prepaid|not[ -]*owed|no[ -]*cost|non[ -]*chargeable|no[ -]*charge|writ(?:e|ten)[ -]*off|waived|pending|unbilled|not[ -]*due|'
                              r'\b(?:cents?|micros?|minor units?|thousands?|million[s]?|per\s*\d+)\b|¢', text, re.I),
                f'{loc}. Confirm which charges are included before checking this bill.')
        require(not (_INACTIVE.search(text) or _ACCOUNT.search(text)),
                f'{loc}. Keep account activity separate from current items.')
        if 'asset' in row:
            # A product or resource code does not prove two identical purchases.
            row['reference'] = row.pop('asset')
        if kind == 'tax':
            require(_TAX.search(text) and not re.search(r'inclu|exempt|withheld', text, re.I),
                    f'{loc}. Confirm the tax line description.')
        else:
            require(not _TAX.search(text),
                    f'{loc}. Check whether this row is tax.')
        if kind == 'charge' and re.search('credit', text, re.I):
            require(value.casefold() == 'usage' and re.fullmatch(r'[a-z][a-z -]+ credits', text, re.I)
                    and not re.search(r'account|unused|return|applied|promot|refund|adjust|service|sla\b|'
                                      r'granted|free|remaining|bonus|discount|rebate|redeem|prepaid', text, re.I),
                    f'{loc}. Distinguish purchased units from a credit against the bill.')
            row['metered_credits'] = value, loc
        if 'status' in row:
            status, loc = row.pop('status')
            status = ' '.join(status.casefold().split())
            if status in _INCLUDED:
                if 'line' in row:
                    doc.dispute_ids.append((row['line'][0], row['amount'][0], loc))
                else:
                    doc.disputes.append((row['description'][0], row['amount'][0], loc))
            else:
                require(status in ('', 'undisputed', 'not disputed'),
                        f'{loc}. Confirm whether the disputed item is included in the total.')
                if not status:
                    doc.blank_status = True
        doc.lines.append(row)
    require(doc.lines and any(row['kind'][0] == 'charge' for row in doc.lines), _SCHEMA)
    _controls(doc, fields)
    return doc


def _pairs(sheet, number, cells):
    from .regions import _location
    nonempty = [(i, value.strip()) for i, value in enumerate(cells) if value.strip()]
    issue = f'Sheet {sheet}, row {number}. Identify each invoice field and its value.'
    require(nonempty and len(nonempty) % 2 == 0, issue)
    for (i, label), (j, value) in zip(nonempty[::2], nonempty[1::2]):
        require(control(label) and j == i + 1, issue)
        yield label, value, _location(sheet, number, j)


def extract(sheets):
    """A single categorized table and paired controls, optionally on a keyed sheet."""
    from .regions import _location, _receipts
    header = None
    for sheet, data in sheets:
        for number, cells in data[:24]:
            if not candidate(cells):
                continue
            if header is not None:
                require(sheet == header[0] and cells == header[2], _OWNER)
                continue
            header = sheet, number, cells
    if header is None:
        return None
    source, start, headers = header
    category = roles(headers).index("category")
    fields, rows = [], []
    owners = set()
    control_sheet = None
    field_sheets = set()
    receipts = folio.Document()
    for sheet, data in sheets:
        if sheet != source and _receipts(receipts, sheet, data):
            owners.add(sheet)
            fields.append((data[0][1][0], *receipts.fields[-1][1:]))
            continue
        active = False
        for number, cells in data:
            tables.checkpoint()
            if sheet == source and number == start:
                active = True
                continue
            if active and cells == headers:
                require(rows and 'line' in roles(headers), 'Include unique line IDs across repeated item headings.')
                continue
            if active and len(cells) <= len(headers):
                padded = cells + [''] * (len(headers) - len(cells))
                # A labeled closing control never substitutes for an item.
                if not control(padded[0]) or folio.key(padded[category]) in _KINDS:
                    rows.append([(v, _location(sheet, number, i)) for i, v in enumerate(padded)])
                    continue
            active = False
            for label, value, loc in _pairs(sheet, number, cells):
                if control(label) in ('invoice', 'internal'):
                    require(sheet not in owners, _OWNER)
                    owners.add(sheet)
                if control(label) not in IDENTITY:
                    require(control_sheet in (None, sheet), _OWNER)
                    control_sheet = sheet
                field_sheets.add(sheet)
                fields.append((label, value, loc))
    # One fully identified invoice and one bare item schedule. All financial
    # controls must be on the invoice. Never extend this exception to receipts.
    missing = len(owners) != len(sheets)
    if missing:
        require(all(getattr(data, 'tab_role', None) == ('items' if sheet == source else 'summary')
                    for sheet, data in sheets),
                'Check the sheet titles. Include the invoice number on each sheet before combining them.')
        kinds = {control(k) for k, _, _ in fields}
        require(len(sheets) == 2 and owners == field_sheets == {control_sheet}
                and source != control_sheet and not receipts.receipts
                and {'issuer','account','period','currency','billed','payable'} <= kinds
                and len({'invoice','internal'} & kinds) == 1
                and not {'prior','account_credit'} & kinds,
                'Include the same invoice number on every item and summary sheet.')
    doc = build(fields, headers, rows)
    code = next(value for k, value, _ in doc.fields if k == 'currency')
    require(all((getattr(data, 'tab_words', set()) & SUPPORTED) <= {code} for _, data in sheets),
            'Check the currency on each sheet before combining these figures.')
    if missing:
        loc = next(loc for k, _, loc in doc.fields if k in ('invoice','internal'))
        doc.unlinked = source, control_sheet, loc
    doc.receipts = receipts.receipts
    return doc
