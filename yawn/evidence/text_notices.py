"""Bounded, read-only text evidence. Never return source strings in a preview."""
from dataclasses import dataclass
from html import unescape
import re

from . import tables


@dataclass(frozen=True, slots=True)
class Fragment:
    line: int
    start: int
    end: int
    text: str

    @property
    def source(self):
        return f'Line {self.line}'

    def span(self):
        return dict(line=self.line, start=self.start, end=self.end)


def decode(raw):
    """Indices refer to Unicode code points after the optional UTF-8 BOM."""
    if not raw or len(raw) > 512_000 or raw.startswith((b'PK\x03\x04', b'%PDF')):
        return None
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeError:
        return None
    if not text.strip() or tables.CONTROL.search(text) or text.lstrip().startswith(('[','{')):
        return None
    return text


def fragments(text):
    """Accept a small static HTML vocabulary, with no hidden or active content.

    This is a data reader. No browser DOM, external references or script engine.
    Spans include inline markup, so even entity decoding leaves source coordinates
    intact. The recognizer must consume the entire iterator before settling.
    """
    if not re.match(r'\s*<(?:!doctype|html|body|table|div|p|h[1-6])\b', text, re.I):
        pos = 0
        for line, raw in enumerate(text.splitlines(keepends=True), 1):
            if line % 128 == 1:
                tables.checkpoint()
            data = raw.rstrip('\r\n')
            if data.strip():
                yield Fragment(line, pos, pos+len(data), data)
            pos += len(raw)
        return
    if len(text) > 128_000:
        raise tables.Invalid(tables.SIZE)
    stack = []
    pieces = []
    start, last, line, first = 0, 0, 1, 1
    for index, tag in enumerate(re.finditer(r'<[^<>]*>|\Z', text)):
        if index % 128 == 0:
            tables.checkpoint()
        if index > 16_384:
            raise tables.Invalid(tables.SIZE)
        chunk = text[last:tag.start()]
        if '<' in chunk:
            raise tables.Invalid(tables.FORMAT)
        data = chunk.strip()
        if data:
            if not pieces:
                start = last + len(chunk) - len(chunk.lstrip())
                first = line + chunk[:start-last].count('\n')
            pieces.append(unescape(chunk))
        elif pieces and chunk:
            # A visual gap between inline fragments cannot join two amounts.
            pieces.append(' ')
        line += text.count('\n', last, tag.end())
        last = tag.end()
        marker = tag[0][1:-1].strip().lower()
        if marker == '!doctype html' and not stack and not pieces:
            continue
        closing = marker.startswith('/')
        name = marker[1:] if closing else marker
        if name == 'br/':
            name = 'br'
        if name not in ('', 'html','body','table','thead','tbody','tfoot','tr','th','td',
                        'h1','h2','h3','h4','h5','h6','div','p','strong','b','span','em','i','br'):
            raise tables.Invalid(tables.FORMAT)
        if closing:
            if not stack or stack.pop() != name:
                raise tables.Invalid(tables.FORMAT)
        elif name and name != 'br':
            if len(stack) >= 24 or (name in ('table','tr','th','td') and name in stack):
                raise tables.Invalid(tables.FORMAT)
            stack.append(name)
        if name in ('td','th'):
            if closing:
                pieces.append('\t')
        elif name not in ('strong','b','span','i','em') and pieces:
            joined = ''.join(pieces).strip()
            if joined:
                yield Fragment(first, start, tag.start(), joined)
            pieces = []
    if stack:
        raise tables.Invalid(tables.FORMAT)


# A topic word alone (e.g. "dispute policy") is insufficient. Require a
# status, a current assertion, or an explicit event, then check its context.
_DISPUTED = re.compile(
    r'\b(?:disputed|contested|in dispute|under dispute|being disputed|'
    r'(?:active|open|pending|ongoing|unresolved|current) disputes?|'
    r'dispute(?: status)?(?: is| remains| has been)? (?:still )?(?:open|active|unresolved|pending|filed|raised|yes|true)|'
    r'(?:customer|client|buyer|recipient|subscriber|we|i) (?:disputes?|contests?|'
    r'(?:has |have )?(?:raised|filed|opened) (?:a )?dispute|(?:is|are|am) disputing))\b')
# A fragment about one line or a past event cannot clear a whole invoice.
_SUBJECT = r'(?:(?:the )?(?:customer|client|buyer|recipient|subscriber)|we|i)'
_OBJECT = r'(?:this|the) (?:invoice|bill|statement)'
_CLEAR = re.compile(
    rf'(?:dispute status (?:is )?(?:undisputed|none|no)|no (?:open |active |outstanding )?disputes?|'
    rf'{_OBJECT} is (?:undisputed|not disputed|not in dispute)|'
    rf'{_SUBJECT} (?:does|do) not dispute {_OBJECT})')
_OPEN = re.compile(
    rf'(?:(?:invoice )?(?:dispute status|status) (?:is )?(?:open|disputed|pending|active)|'
    rf'{_SUBJECT} disputes? {_OBJECT}|{_OBJECT} is (?:disputed|in dispute|contested)|'
    rf'(?:invoice|bill|statement) in dispute|(?:an? )?(?:open|active|pending) dispute)')


def status_line(text):
    """Only complete, affirmative statements may accompany a checked balance."""
    if not re.fullmatch(r'[A-Za-z :,.\t-]+', text):
        return None
    words = ' '.join(re.sub(r'[:,.\t-]', ' ', text.lower()).split())
    if _CLEAR.fullmatch(words):
        return 'undisputed'
    if _OPEN.fullmatch(words):
        return 'dispute'
    return None


_NONCURRENT = re.compile(
    r"\b(?:if|when|should|could|may|might|would|can|example|sample|hypothetical|"
    r"policy|terms|instructions?|how to|for help|any disputed|all disputed|please|must|right to|never|no longer|not|"
    r"for disputed|disputed charges are|disputed amounts are|include disputed|report disputed|"
    r"was|were|past|former|previous(?:ly)?|prior|last month|history|historical|in the past|"
    r"resolved|settled|closed|withdrawn|rejected|dismissed|cancelled dispute|"
    r"nothing (?:else )?(?:remains |is )?(?:in dispute|disputed|contested)|"
    r"no|none|false|isn.t|aren.t|doesn.t|don.t|hasn.t|haven.t|without)\b")
_EVENTS = {
    'pending_credit': (r'credit(?: note)?s?.{0,30}\b(?:pending|awaiting|unapplied)|pending credits?',
                       'A credit may still be pending.'),
    'unapplied_payment': (r'unapplied payments?|payments?.{0,30}\b(?:unapplied|unallocated|not applied)',
                          'Check whether the payment was applied.'),
    'refund': (r'pending refunds?|refunds?.{0,30}\b(?:pending|awaiting|processing)',
               'A refund may still be processing.'),
    'adjustment': (r'(?:pending|outstanding) adjustments?|adjustments? (?:are |is )?(?:pending|outstanding)',
                   'Check the outstanding adjustment.'),
    'reversal': (r'reversed (?:charges?|payments?|transactions?)|(?:charges?|payments?|transactions?) (?:has been |is )?reversed',
                 'Check the reversal with the issuer.'),
    'duplicate': (r'duplicate (?:invoice|statement|payment|receipt|charge)(?:s| reference)?',
                  'Check for a duplicate record.'),
    'void': (r'(?:invoice|statement|bill)(?: status)? (?:is )?(?:void(?:ed)?|cancelled|canceled)|'
             r'(?:void(?:ed)?|cancelled|canceled) (?:invoice|statement|bill)', 'Check whether the bill is still valid.'),
    'amendment': (r'(?:amended|revised|corrected) (?:invoice|statement|bill)',
                  'Check which version of this bill applies.'),
    'provisional': (r'provisional|draft invoice|estimated (?:amount|balance|total)',
                    'Check for a final statement.'),
    'schedule': (r'missing (?:supporting )?schedule|schedule (?:is )?missing',
                 'Request the missing schedule.'),
    'payment_difference': (r'(?:under|over)(?:paid|payments?)', 'Check the payment difference.'),
    'investigation': (r'(?:under|subject to) investigation', 'Check which charges are under investigation.'),
}
_EVENTS = {kind: (re.compile(r'\b(?:'+pattern+r')\b'), note) for kind,(pattern,note) in _EVENTS.items()}


# A column name describes the records that follow. It cannot establish the
# value of the field. Structured readers retain ownership of row-level flags.
_COLUMN = re.compile(
    r'^(?:(?:line|item|charge|invoice|account) )?(?:is )?(?:disputed|contested|undisputed|disputed amount|disputed charges?|'
    r'dispute(?: status| flag)?|pending credit|unapplied payment|duplicate invoice)$')
_PAIR = re.compile(
    r'^(?:invoice )?(?:dispute(?: status)?|is disputed|disputed|status|flag|disputed amount)$')


def _heading(text):
    cells = [cell.strip(' "\'').lower().replace('_', ' ') for cell in
             re.split(r'[,;|\t]| {2,}', text) if cell.strip()]
    if len(cells) < 2 or not any(_COLUMN.fullmatch(c) for c in cells):
        return False
    if len(cells) == 2 and _PAIR.fullmatch(cells[0]):
        if cells[0] == 'disputed amount' and re.fullmatch(r'[0-9]+(?:[.,][0-9]+)?', cells[1]):
            return False
        return cells[1] not in ('yes','true','no','false','disputed','undisputed','open','active','pending')
    if any(c in ('amount','currency','invoice','invoice id','line id','service','customer','item',
                  'description','status','balance','flag') for c in cells):
        return True
    return not any(re.fullmatch(r'[0-9]+(?:[.,][0-9]+)?', c) for c in cells)


def signals(text):
    if text.strip().lower() in ('disputed','undisputed','contested','uncontested') or _heading(text):
        return
    for part in re.split(r'(?<!\d)\.(?=\s|$)|[;!]|\b(?:but|however)\b', text.casefold()):
        if not part.strip() or '?' in part:
            continue
        words = ' '.join(re.sub(r'[^\w\']+', ' ', part).split())
        if _CLEAR.fullmatch(words):
            yield 'undisputed', ''
            continue
        # "not applied" is itself the warning. Do not treat its "not"
        # as negation of the warning, or infer any payment amount.
        context = words.replace('not applied', 'unapplied').replace('not resolved', 'unresolved')
        # Preserve a concrete open report with a separate follow-up instruction.
        # Recognition of the warning alone never admits the line to settlement.
        present = re.split(r'\b(?:please|and will|and must|and should|and no|and not|but|ignore)\b', context)[0].strip()
        if _NONCURRENT.search(context) and (_NONCURRENT.search(present) or not _DISPUTED.search(present)):
            if re.fullmatch(r'(?:all )?disputed (?:items|charges) are under investigation', words):
                yield 'dispute', 'A dispute is reported. Confirm what it covers with the issuer.'
            continue
        if not present:
            continue
        if (re.fullmatch(r'disputed (?:charges?|amounts?|items?|invoices?)', words)
                or re.fullmatch(r'disputed (?:amount|charges?) (?:[a-z]{3} )?0(?: 0+)?', words)):
            continue
        if _DISPUTED.search(context):
            yield 'dispute', 'A dispute is reported. Confirm what it covers with the issuer.'
        for kind, (pattern, note) in _EVENTS.items():
            if pattern.search(words):
                yield kind, note


def notices(raw):
    """Only current explicit reports support a warning. Silence proves nothing."""
    result = dict(dispute='unknown', warnings=[], coverage='unreadable')
    text = decode(raw)
    if text is None:
        return result
    found = set()
    result['coverage'] = 'partial'
    try:
        for index, fragment in enumerate(fragments(text)):
            if index >= 8192:
                break
            if len(fragment.text) > tables.MAX_LENGTH:
                continue
            for kind, message in signals(fragment.text):
                found.add(kind)
                if message and len(result['warnings']) < 40:
                    result['warnings'].append(dict(kind=kind, message=message, **fragment.span()))
    except tables.Invalid:
        pass
    if 'dispute' in found:
        result['dispute'] = 'disputed'
    elif 'undisputed' in found:
        result['dispute'] = 'undisputed'
    return result
