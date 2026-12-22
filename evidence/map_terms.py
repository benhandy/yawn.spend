"""Shared rejection rules for candidate postings and printed identifiers."""
import re

from . import charges, meanings, normalize

_UNSAFE = re.compile(r'possible|offset|surcharge|unallocated|unapplied|withhold|unresolved|'
                     r'additionalfee|unidentified|unknown|overdue|levy|heldback|deduction|'
                     r'unbilled|optional|refundable|unsettled|accrued|miscellaneous|'
                     r'suspense|unrecognized|unclassified|subtotal|unrelated|adjustment|'
                     r'priorperiod|chargeback|carryover|rebate|uncertain|unassigned|unallocable|'
                     r'unlabel|unclassified|unspecified|incorrect|elsewhere|foreigncharge|'
                     r'underprotest|holdback|rebill|additionalcharge|hidden|skipped|'
                     r'openitem|contingenc|manualcharge|override|discretionary|toverify|'
                     r'underreview|outofscope|notincluded|debit|liability|possiblefee|'
                     r'failed|returned|deposit|reversal|disallow|retention|estimate|'
                     r'provisional|unconfirmed|unauthorized|rounding|unverified|reversed')


def noncurrent(label):
    """Explicitly historical, future, draft or archived labels need their own scope."""
    return bool(re.search(r'\b(?:archived|closed|historical|historic|history|past|earlier|prior|previous|'
                          r'draft|superseded|future|planned|planning|estimated|estimate|'
                          r'(?:former|old) +(?:services?|work|charges?|usage|items?|line items?|storage|support|compute)|'
                          r'(?:last|preceding) +(?:(?:billing|invoice|service|account) +)?'
                          r'(?:month|year|period|quarter|cycle)|'
                          r'cumulative|ytd|qtd|mtd|(?:year|quarter|month|period) +to +date|'
                          r'(?:brought|carried) +forward)\b',
                          label.replace('_', ' ').replace('-', ' '), re.I))


_DIGITAL_TRANSFER = re.compile(
    r'(?:(?:cloud|storage|object storage|regional|cross[- ]region|inter[- ]region|outbound|inbound|'
    r'internet|private|public|metered|billed|cdn|network) ){0,3}'
    r'(?:data|network|file|packet|object|storage) transfers?'
    r'(?: (?:ingress|egress|outbound|inbound|services?))?',
    re.I,
)


def digital_transfer(label):
    """A whole technical description, usable only in an already scoped service table."""
    return len(label) <= 96 and bool(_DIGITAL_TRANSFER.fullmatch(' '.join(label.split())))


def qualified(label):
    text = meanings.service_text(label)
    if re.search(r'\b(?:budget\w*|gratis|free|complimentary|hypothetical|mock|dummy|synthetic|fictitious|'
                 r'forecast\w*|projected|illustrative|simulated|sample|indicative|proposed|invalid|held|blocked|refused|declined|unbillable|test|demo|example|fake|counts?|number of|quantity|qty|consumed|used|units?|minutes?)\b',text):
        return True
    return bool(_UNSAFE.search(charges.key(text)) or re.search(
        r'liabilit|withoutcharge|uncharged|unbilled|unpaid|pending|cancel|reversal|'
        r'disallow|disput|noncharge|nonbill|void|freeofcharge|overcharg|'
        r'investigat|approval|prepay|transfer|journal|deduct|withheld|error|erroneous|reference|proforma|ineligible|'
        r'unapproved|exempt|waiv|unposted|unapplied|suspend|forinfo|provision|'
        r'unclear|unexplained|unconfirmed|notvalid|unrecognised|contingent|'
        r'pending|underquery|unresolved|estimate|disagree|cancel|writeoff|denied',
        charges.key(text)))


def identifier(role, value):
    # A missing allocation may need a remittance. A placeholder must never
    # become a match or an explicit foreign reference merely by comparison.
    label = charges.key(value)
    if role == 'receipt' and not re.fullmatch(r'(?=.*[1-9])[A-Za-z0-9_.-]+|[A-Z]{2,}-[A-Z]{1,8}', value):
        return False
    if role == 'invoice' and not re.search('[1-9]', value):
        return False
    if role in ('line_id','invoice','account','receipt') and re.search(
            r'tbd|tba|missing|none|null|empty|dummy|unconfirmed|xx+|multiple|various|'
            r'noinvoice|noreceipt|noref|unset|unverified|invalid|unavailable|notknown|pending|'
            r'notprovided|notrecorded|notissued|notsupplied|tbc|unknown|unlinked|'
            r'^(?:inv|invoice|id|r|ref|receipt|wire|rcpt)?(?:nil|unk|na|none|notset)[0-9]*$|'
            r'unknown|unapplied|unassigned|unallocated|unresolved|proforma|provisional|cancel|'
            r'notapplicable|notavailable|^na[0-9]*$|estimate|forecast|draft|^0+$|'
            r'^(?:inv|invoice|ref|rcpt|receipt|id|r|acct|account|pay|payment|bill)(?:0+|na)$',label):
        return False
    return (normalize._dimension('line_id' if role=='receipt' else role, value)
            and not re.search(r'proforma|provisional|cancel|estimate|forecast|^unknown|draft', label)
            and not re.fullmatch(r'[0-9]+[.,][0-9]+', value))


def _caption_safe(text):
    from .text_review import _identity
    return (not noncurrent(text) and not re.search(r'\b(?:decimals?|shift|forecast|budget|funds|cleared|spend|what|projected|denominated|figures?|projection|binding|payable|prices?|yen|rupees?|francs?|euros?|dollars?|pounds?|pay|paid|owed|in|no|'
                              r'with|without|withheld|based|journal|account|hundreds?|pence|pennies|cents?|remittance|unpaid|money|due)\b',text,re.I)
            and not set(text.upper().split()) & charges.SUPPORTED
            and _identity('issuer', text) and not qualified(text)
            and not re.search(r'payment|balance|subject|fee|receipt|withhold|suspend|refund|currency|unit|value|amount|scale|quantity|cost|rate|'
                              r'void|unpaid|credit|tax|status|archive|protest|legal|hold|'
                              r'charge|liabilit|notice|interest|debit|collection|surcharge|arrears|'
                              r'obligat|payable|outstanding|waiver|exempt|forgiv|require|remit|debt|'
                              r'moratorium|delinquent|overdue|default|writtenoff|pric|denominat|'
                              r'penalt|prohibit|overrid|offset|uncollectible|insolv|bankrupt|'
                              r'invoice|statement|billing|compensat|confirm|await|'
                              r'release|statute|barred|receivable|multipl|waiv|reject|postpone|'
                              r'convert|exchang|remunera|denied|expense|defer|garnish|impound',
                              charges.key(text)))


def company_caption(text):
    """An unnumbered first-line caption can supply context, never ownership."""
    return (re.fullmatch(r'(?:[A-Z][a-z]+ ){1,4}(?:Ltd|LLC|Inc|Corp|PLC|Limited|Corporation|'
                         r'Systems|Solutions|Group|Studio|Networks|Technologies|Partners|Enterprises|Industries|Labs)', text)
            and _caption_safe(text))


def bare_caption(text):
    """Only flag short name-like titles for review. Do not assign an issuer."""
    return (re.fullmatch(r'(?:[A-Z][a-z]+ ){1,4}(?:AI|ML|IT|Hosting|Press|Media|Publishing|Agency|Works|'
                         r'Services|Engineering|Software|Cloud|Research|Analytics|Health|Consulting|'
                         r'Digital|Energy|Compute|Storage|Records|Logistics|Data|Design|Communications)', text)
            and _caption_safe(text)
            and not re.search(
                r'\b(?:all|any|as|at|by|for|from|of|on|or|to|under|over|and|the|until|after|before|'
                r'non|not|never|none|must|shall|may|can|cannot|stop|cancel|suspend|delay|refuse|'
                r'open|closed|active|urgent|past|future|late|early|cash|bank|wire|expressed|'
                r'order|terms|signed|signature|proof|memo|warning|error|disclaimer|'
                r'information(?:al)?|summary|details?|notes?|lines?|period|month|date|'
                r'free|trial|per|plus|minus|less|now|hours?|days?|weeks?|years?|counts?|'
                r'liable|contract|claims?|sue|litigation|proceedings|judgment|enforceable|'
                r'issuer|supplier|provider|vendor|customer|client|sender|recipient|payer|'
                r'creditor|debtor|waiver|zero|net|gross|minor|units?|micro|yuan|pesos?|rand|'
                r'won|paise|reais|kroner|krona|dinars?|dirhams?|rubles?)\b', text, re.I)
            and not meanings._HOLD.search(text.lower()))


def sku(text):
    """Keep a printed stock code as context, never as a unique posting ID."""
    match = re.fullmatch(r'([A-Za-z]{1,5})-?[0-9]{1,16}', text)
    return (match and match[1].upper() not in charges.SUPPORTED
            and identifier('line_id', text) and not qualified(text)
            and not re.search(r'tax|fee|total|price|due|cost|paid|owe|hold|vat|gst|free|pay|rate|debt', text, re.I))


# Explicit exclusions must identify the other invoice and declare the scope
# of the payment. No free-form memo or bare matching amount is sufficient.
_EXCLUSION = re.compile(
    r'(?:separate|unrelated) (?:receipt|payment) for invoice (?P<ref>[A-Za-z0-9_-]+)'
    r'(?: only)?[.:,] +(?:payment (?:received|applied) )?(?P<code>[A-Z]{3}) '
    r'(?P<amount>[0-9]+(?:[.,][0-9]+)?)', re.I)


def exclusion(text, invoice, currency):
    m = _EXCLUSION.fullmatch(text)
    if (m and m['code'] == currency and identifier('invoice',m['ref']) and invoice
            and charges.key(m['ref']) != charges.key(invoice)
            and re.search('[1-9]',m['amount'])):
        return m


def status(text):
    from .text_notices import status_line
    state = status_line(text)
    if state:
        return state
    line = ' '.join(text.lower().split()).rstrip('.')
    if re.fullmatch(r'(?:(?:the )?customer disputes|we dispute|i dispute) (?:this invoice|these charges|this bill)',line):
        return 'dispute'
    if re.fullmatch(r'(?:there is )?no dispute(?: has been raised| about (?:these|the) charges)?',line):
        return 'undisputed'
    if re.fullmatch(
            r'(?:(?:a )?(?:part|portion) of (?:this|the) invoice is (?:in dispute|disputed)|'
            r'disputed charge on this invoice|(?:the )?customer (?:has disputed|disputes) '
            r'(?:the amount due|this invoice|the service charges)(?:\. review pending)?)', line):
        return 'dispute'
    if re.fullmatch(
            r'(?:no disputes? on this invoice|no charges are disputed|'
            r'(?:the )?customer has not disputed (?:this invoice|any charge)|'
            r'(?:the )?customer confirms this (?:bill|invoice) is not disputed)', line):
        return 'undisputed'
