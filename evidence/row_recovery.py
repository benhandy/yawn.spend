"""Offer a financial role only when the printed label supports that meaning."""
import re


_TAX_LABEL = r'(?:(?:local|municipal|state|provincial|regional|federal|sales|service) tax|tax|vat|gst|hst)'
_DOCUMENT = r'(?:this|the current) (?:invoice|bill)'
_ROLES = {
    'tax': (fr'{_TAX_LABEL}(?: charged| collected)? (?:on|for) {_DOCUMENT}|'
            fr'{_TAX_LABEL} charged(?: for (?:current services|this period))?'),
    'credit': (fr'(?:(?:service|invoice|promotional|subscription|contract|volume|usage) )?'
               fr'credits? (?:applied to|deducted(?: from)?|against) {_DOCUMENT}|'
               r'(?:service|invoice|promotional|subscription|contract|volume|usage) credits? deducted'
               r'(?: from current charges)?|(?:service |invoice )?allowance deducted from '
               fr'(?:current charges|{_DOCUMENT})'),
    'subtotal': (r'(?:services|service charges|charges|total) before (?:both )?'
                 r'(?:tax and (?:credits|adjustments)|adjustments and tax|credits and tax)|'
                 r'service (?:items|lines|charges) subtotal|subtotal for current services'),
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
