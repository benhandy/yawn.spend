"""Propose one complete service schedule for customer review.

No row values or totals enter the choice. The caller must still verify every
extension, including those whose headings need a priced schedule for context.
"""
import re

from . import map_grid, map_regions


_ROLES = {'service', 'amount', 'qty', 'rate', 'line_id', 'list_price', 'unit',
          'sku', 'allocation', 'currency', 'invoice', 'status', 'period', 'work_date'}
_EXTRA = {
    'line_id': 'ticket ticketid ticketnumber rowid jobid',
    'service': 'resourcename servicename partdescription productname',
    'unit': 'unit uom unitofmeasure',
    'list_price': 'listprice listrate listunitprice listunitrate',
    'rate': 'unitfee unitcharge hourlyrate effectiverate dailyprice dailyrate dayrate weeklyrate monthlyrate',
    'qty': 'quantitybilled billedquantity usagequantity unitsconsumed days weeks months',
    'allocation': 'allocation department project costcenter costcentre team workspace',
}
_ALIASES = {name: role for role, names in _EXTRA.items() for name in names.split()}
# Do not discard either half of a bilingual heading. The translation must
# independently name the same role as the other half.
_TRANSLATIONS = {
    'trabajo': 'service', 'servicio': 'service', 'descripción': 'service',
    'unidades': 'qty', 'cantidad': 'qty', 'tarifa': 'rate', 'precio unitario': 'rate',
    'importe': 'amount', 'monto': 'amount', 'moneda': 'currency', 'factura': 'invoice',
    'prestation': 'service', 'travail': 'service', 'quantité': 'qty', 'unités': 'qty',
    'tarif': 'rate', 'prix unitaire': 'rate', 'montant': 'amount', 'devise': 'currency',
}

# Use whole phrases with bounded vocabulary. A qualifier outside this
# grammar (e.g. "estimated" or "prepaid") invalidates the entire phrase.
_DOMAIN = (r'work|service|job|task|labou?r|hire|rental|delivery|production|field|site|'
           r'supply|meter|lot|batch|route|call|visit|operation|project|resource|'
           r'processing|assay|plot|cycle|transport|storage|material|equipment|'
           r'usage|consulting|maintenance|support|repair|installation|freight|handling')
_DESCRIPTION = re.compile(
    rf'(?:(?:{_DOMAIN}) )?(?:task|workstream|work stream|job|operation|activity|'
    r'route|dispatch|stage|batch|detail|details|description|line|movement|log|'
    r'engagement|component|facility|visit|deliverable|assignment|procedure)')
_COST = re.compile(rf'(?:{_DOMAIN}|billable|extended|line|item|actual|metered) '
                   r'(?:amount|value|cost|fees?|charges?|extension)')
# These headings alone are insufficient evidence of a monetary posting.
_PRICED = re.compile(
    rf'value|extended|extension|total price|(?:{_DOMAIN}|agreed|additional|contract|net|supplement) '
    r'(?:yield|draw|consideration|accrual|earned|billed)|'
    r'(?:fees?|spend|charges?|cost|revenue|wharfage|freight|rent|earnings) (?:carried|booked|raised|earned)|'
    r'billed for (?:run|work|service|job|visit|usage)|(?:other|additional) fees')


def _role(label):
    name = map_grid._NAME(label)
    if name in ('paymentamount', 'receiptamount', 'appliedamount', 'billedtotal'):
        return None
    if name in ('date','servicedate','workdate'):
        return 'work_date'
    if name in ('status','billingstatus'):
        return None
    if name == 'value':
        return 'priced'
    role = map_grid._field(label) or _ALIASES.get(name)
    if role:
        return role
    if '/' in label:
        left, _, right = (s.strip() for s in label.partition('/'))
        if '/' in right:
            return None
        if right in _TRANSLATIONS:
            left, right = right, left
        translated = _TRANSLATIONS.get(left)
        return translated if translated and translated == _role(right) else None
    words = label.replace('_', ' ').replace('-', ' ')
    if re.fullmatch(rf'(?:{_DOMAIN}|cloud|platform|network|api|software|technical|site|product) '
                    r'(?:service|operation|job|activity|location|description|task)',words):
        return 'service'
    if _DESCRIPTION.fullmatch(words):
        return 'service'
    if _PRICED.fullmatch(words):
        return 'priced'
    # Only reuse the regional cost vocabulary here. Check uniqueness and
    # coverage on the real columns below, including list prices and units.
    if not re.search(r'\b(?:total|tax|payable|debit)\b', words) and (
            _COST.fullmatch(words) or map_regions.propose({0: 'Service', 1: words})):
        return 'amount'


_DURATION = {'hours':'hour','days':'day','weeks':'week','months':'month',
             'hourlyrate':'hour','dailyprice':'day','dayrate':'day',
             'dailyrate':'day','weeklyrate':'week','monthlyrate':'month'}


def duration(label):
    return _DURATION.get(map_grid._NAME(label))


def heading(cells):
    """Map roles to original (possibly sparse) column indices, or decline."""
    if not 2 <= len(cells) <= len(_ROLES):
        return None
    fields = {}
    needs_pricing = False
    # A repeated unit stem can link the count to its per-unit rate. Both
    # columns and an independently named line amount must still be present.
    linked={}
    if len(cells)==4:
        for j,label in cells.items():
            match=re.fullmatch(r'([a-z]{3,16})s',label.lower())
            if not match:
                continue
            unit=match[1]
            if unit not in ('token','request','record','call','minute','hour','day','month','week','seat',
                            'node','session','job','batch','page','shift','visit','order','license',
                            'reader','user','device','machine','message','query','project','task','run'):
                continue
            for k,other in cells.items():
                if other.lower() in (unit+' rate',unit+' fee','per '+unit,'price per '+unit):
                    linked.update({j:'qty',k:'rate'})
    for index, label in cells.items():
        if len(label) > 64:
            return None
        role = linked.get(index) or _role(' '.join(label.lower().split()))
        if role == 'priced':
            needs_pricing = True
            role = 'amount'
        if role not in _ROLES or role in fields:
            return None
        fields[role] = index
    if not {'service', 'amount'} <= fields.keys():
        return None
    if needs_pricing or fields.keys() & {'qty', 'rate', 'list_price', 'unit'}:
        if not {'qty', 'rate'} <= fields.keys():
            return None
    if 'qty' in fields:
        qty=duration(cells[fields['qty']])
        rate=duration(cells[fields['rate']])
        if rate and (qty!=rate and (qty or 'unit' not in fields)):
            return None
    return fields
