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

def qualified(label):
    text = meanings.service_text(label)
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
