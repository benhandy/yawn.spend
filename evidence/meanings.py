"""Candidate fields and signed line descriptions for itemized invoice tables.

These checks never read amounts. The caller checks uniqueness, ownership,
units, signs, repeated controls and accounting relationships before use.
"""
import re
import unicodedata

from . import charges, regions


# Closed names only. A line extension, an invoice total and an amount due
# have independent meanings even when they happen to be identical.
_FIELDS = {
    'invoice': (*charges.INVOICE, 'invoiceno', 'invoicenbr', 'invoiceidentifier',
                'invoiceref', 'invoicereference'),
    'bill_to': ('customer','customername','billto','billedto'),
    'account': ('account', 'accountid', 'accountnumber', 'accountno', 'billingaccount',
                'billingaccountid', 'billingaccountnumber'),
    'issuer': ('issuer', 'invoiceissuer', 'issuedby', 'billedby', 'supplier', 'vendor', 'provider'),
    'revision': ('revision', 'invoicerevision', 'invoiceversion'),
    'currency': (*charges.CURRENCY, 'isocurrency', 'isocurrencycode', 'invoicecurrency'),
    'start': ('periodstart', 'serviceperiodstart', 'billingperiodstart', 'servicestart'),
    'end': ('periodend', 'serviceperiodend', 'billingperiodend', 'serviceend',
            'periodendinclusive', 'serviceperiodendinclusive'),
    'period': ('period', 'serviceperiod', 'billingperiod', 'servicemonth', 'billingmonth'),
    'service': ('service', 'servicename', 'product', 'productname', 'item', 'description',
                'servicedescription', 'itemdescription', 'linedescription', 'chargedescription',
                'usagedescription', 'lineitemdescription', 'model', 'modelname', 'offering', 'plan'),
    'line_id': (*charges.ID, 'linekey', 'linereference', 'lineidentifier', 'itemid'),
    'kind': ('type', 'kind', 'linetype', 'linekind', 'itemtype', 'chargetype', 'chargekind',
             'transactiontype', 'recordtype', 'linecategory', 'lineitemtype'),
    'department': ('department', 'departmentid', 'departmentname'),
    'project': ('project', 'projectid', 'projectname', 'projectcode'),
    'team': ('team', 'teamid', 'teamname'),
    'amount': ('lineamount', 'linecharge', 'linecost', 'linetotal', 'lineitemamount',
               'lineitemtotal', 'itemamount', 'itemtotal', 'extendedamount', 'extendedcost',
               'extendedprice', 'chargeamount'),
    'quantity': ('quantity', 'qty', 'usagequantity', 'billablequantity', 'unitsbilled',
                 'billableunits', 'unitsconsumed', 'units', 'seats', 'seatcount', 'licensecount'),
    'rate': ('unitprice', 'unitrate', 'unitcost', 'priceperunit', 'rateperunit', 'costperunit'),
    'quantity_tokens': ('tokens', 'tokencount', 'tokenquantity', 'tokensused', 'inputtokens',
                        'outputtokens', 'cachedinputtokens', 'reasoningtokens'),
    'quantity_requests': ('requests', 'requestcount', 'requestquantity', 'apirequests'),
    'total': ('invoicetotal', 'totalinvoiced', 'totalinvoiceamount', 'invoicetotalamount'),
    'paid': ('amountpaid', 'paidamount', 'paid'),
    'invoice_paid': ('invoicepaidamount', 'amountpaidonthisinvoice',
             'paymentappliedtothisinvoice', 'paymentsappliedtothisinvoice', 'paidonthisinvoice'),
    'opening': ('openingbalance', 'beginningbalance', 'previousbalance', 'priorbalance',
                'balanceforward', 'balancebroughtforward'),
    'due': ('amountdue', 'due', 'balancedue', 'totaldue', 'totalamountdue', 'amountpayable',
            'outstandingbalance', 'closingbalance', 'remainingbalance', 'invoicedueamount'),
    'disputed': ('disputed', 'isdisputed', 'disputedflag', 'disputeflag'),
    'status': ('disputestatus',),
    'included': ('includedininvoice','includedininvoicetotal','includedinbill','includedintotal'),
    'tax': ('invoicetax', 'invoicetaxamount', 'invoicetaxtotal', 'totalinvoicetax'),
    'credit': ('invoicecredit', 'invoicecreditamount', 'invoicecredittotal', 'totalinvoicecredit'),
    'discount': ('invoicediscount', 'invoicediscountamount', 'invoicediscounttotal', 'totalinvoicediscount'),
}
_LOOKUP = {name: role for role, names in _FIELDS.items() for name in names}
_ITEM_MONEY = {'amount', 'amt', 'cost', 'charge', 'billedamount', 'billedcost', 'signedamount'}
_PRICE = re.compile(r'(?:price|cost|rate)\s*(?:per|/)\s*'
                    r'(?:(?P<tokens>(?:1 )?million|1000000|1,000,000|1m)\s*tokens|'
                    r'(?:(?:1 )?thousand|1,?000|1k)\s*requests)')
_QUANTITY = re.compile(r'(?:quantity|qty)\s*\((tokens|requests)\)')


def _name(label):
    # Never erase an unfamiliar qualifier, currency, sign or unit.
    text = ' '.join(label.strip().lower().split())
    if text in ('invoice #', 'invoice#', 'invoice no.'):
        return 'invoicenumber'
    if text in ('line #', 'line#', 'line no.'):
        return 'linenumber'
    if re.fullmatch(r'[a-z0-9]+(?:[ _-][a-z0-9]+)*', text):
        return re.sub(r'[ _-]', '', text)
    return ''


def roles(header: tuple[str, ...]) -> tuple[str, ...]:
    """Keep each source column, including competing and unresolved fields."""
    names = tuple(map(_name, header))
    fields = [_LOOKUP.get(name, '') for name in names]
    itemized = 'service' in fields
    counted = 'quantity' in fields
    for i, name in enumerate(names):
        if itemized and name in _ITEM_MONEY:
            fields[i] = 'amount'
        elif itemized and counted and name == 'rate':
            fields[i] = 'rate'
        elif not fields[i]:
            label = header[i].strip().lower().replace('_', ' ')
            if basis := _PRICE.fullmatch(label):
                fields[i] = 'rate_million_tokens' if basis['tokens'] else 'rate_thousand_requests'
            elif unit := _QUANTITY.fullmatch(label):
                fields[i] = 'quantity_' + unit[1]
    return tuple(fields)


_TAX = re.compile(r'(?:tax|sales tax|vat|gst|hst)(?: [0-9]{1,3}(?:[.][0-9]{1,5})? ?%)?')
_CREDIT = re.compile(r'(?:(?:service|promotional|promo|invoice|account|full account|sla) )?credit')
_DISCOUNT = re.compile(r'(?:(?:volume|contract|subscription|promotional|invoice|tiered) )?discount')
_SEATS = re.compile(r'(?:ai )?workspace (?:(?:annual|monthly|subscription) )?(?:seats?|licen[cs]es?)')
# Additional exclusions for untyped service labels. The posting reader
# already checks currency codes, payment/control labels and unsafe units.
_HOLD = re.compile(
    r'\b(?:no|not|less|hold|deleted|received|already|review|informational|memo|rejected|disallowed|'
    r'tbd|unknown|true|false|nonpayable|deducted|subtracted|remitted|[x]?[0-9]+[a-z]{3}|'
    r'appeal|comped|forgiven|amounts|unconfirmed|removed|contingent|complimentary|duplicate|missing|ignore|omitted|included|includes|including|'
    r'unit (?:fee|rate|price|charge|value)|each|indicative|suggested|potential|quoted|pro ?forma|'
    r'proposed|projection|tentative|deferred|quotation|unsettled|settled|settlement|payable|pay|'
    r'remittance|reimbursement|allocation|rollover|remaining|allowance|rounding|only|'
    r'dollars?|euros?|pounds?|yen|yuan|francs?|rmb|pence|paise|pennies|hundreds?|billions?|'
    r'non ?posting|omit|preliminary|[kmb]|[0-9]+[xs]|'
    r'x?[0-9]+[kmb]?|unit cost|units|amount|currency|unverified|correction|summary|variance)\b')
_PUNCTUATION = str.maketrans({char: ' ' for char in ',“”‘’"\'–—()&'})


def service_text(text):
    # Preserve accented product names without losing foreign currency
    # symbols, unsupported scripts or instructions in the same cell.
    text = text.lower().translate(_PUNCTUATION)
    if not text.isascii():
        text = ''.join(c for c in unicodedata.normalize('NFD', text) if not unicodedata.combining(c))
    return ' '.join(text.split())


def category(description: str, currency: str, *, service_schedule=False) -> str:
    """Return a candidate line role. Empty means the line needs review."""
    if currency not in charges.SUPPORTED or len(description) > 512:
        return ''
    text = ' '.join(description.lower().split())
    if _TAX.fullmatch(text):
        return 'tax'
    if _CREDIT.fullmatch(text):
        return 'credit'
    if _DISCOUNT.fullmatch(text):
        return 'discount'
    # Validate both named components independently. Joining across quotes
    # can turn a company suffix and the next word into a currency unit.
    pair = re.fullmatch(r'([^",]+),\s*"([^",]+)"', text)
    if pair and all(category(part,currency) == 'charge' for part in pair.groups()):
        return 'charge'
    text = service_text(text)
    role = 'charge'
    if text.endswith(' reversal'):
        text, role = text.removesuffix(' reversal'), 'reversal'
    if service_schedule:
        # An isolated letter can denote a scale. Treat it as a name only
        # between a provider label and a service, retaining all other guards.
        text = re.sub(r'^(supplier|provider|vendor) [a-z] (?=(?:hosting|compute|generation|storage|'
                      r'inference|support|search)\b)', r'\1 ', text)
        if re.fullmatch(r'(?:standard|premium|advanced|professional|business|enterprise) workspace', text):
            return role
    if text == 'tokens' or _SEATS.fullmatch(text):
        return role
    if any(len(w) == 4 and w[0] in 'KMB' and w[1:] in charges.SUPPORTED
           for w in re.findall(r'[A-Z]+', text.upper())):
        return ''
    if text == currency.lower() or _HOLD.search(re.sub(r'[._-]', ' ', text)):
        return ''
    try:
        return role if regions.posting_role(text, currency, '') == 'charge' else ''
    except charges.Invalid:
        return ''
