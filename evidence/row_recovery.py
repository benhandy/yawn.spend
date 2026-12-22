"""Offer a financial role only when the printed label supports that meaning."""
import re


_ROLES = {
    'tax': (r'(?:tax|sales tax|vat|gst|hst)(?: charged| collected)? (?:on|for) '
            r'(?:this|the current) (?:invoice|bill)|tax charged for (?:current services|this period)'),
    'credit': (r'(?:service |invoice )?(?:credit|allowance) (?:applied to|deducted from|against) '
               r'(?:this|the current) (?:invoice|bill)|(?:service |invoice )?credit deducted from current charges'),
    'subtotal': (r'(?:services|service charges|charges|total) before (?:both )?'
                 r'(?:tax and (?:credits|adjustments)|adjustments and tax|credits and tax)'),
    'opening': (r'(?:balance|amount) (?:brought|carried) forward from '
                r'(?:the )?(?:previous|prior|last) (?:invoice|bill|period|statement|cycle)'),
}
_PATTERNS = {role: re.compile(pattern, re.I) for role, pattern in _ROLES.items()}
_HINTS = {
    'tax': ('Tax on this invoice', 'This tax adds to current service charges.'),
    'credit': ('Credit on this invoice', 'This credit reduces current charges.'),
    'subtotal': ('Service subtotal', 'This amount checks the service lines before tax and credits.'),
    'opening': ('Opening balance', 'This balance carries over from an earlier bill.'),
}


def role(label):
    # Keep punctuation, parentheses and qualifiers significant. Normalizing
    # whitespace cannot turn a conditional or estimated amount into a posting.
    words = ' '.join(label.split())
    return next((name for name, pattern in _PATTERNS.items() if pattern.fullmatch(words)), None)


def question(number, label, value, meaning, nearby, scope):
    action, effect = _HINTS[meaning]
    return dict(id=number, role=meaning, recovery=True, source=label.source, label=label.text,
                value=value.text, valueSource=value.source, nearby=nearby, scope=scope,
                title='What does this entry represent?',
                detail=effect + ' Choose “I’m not sure” if the issuer needs to explain it.',
                options=[dict(label=action)])
