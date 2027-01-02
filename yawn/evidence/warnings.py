"""Independent, document-level notices. No identity or amount is inferred."""
from . import meanings, tables, text_notices
from .charges import Invalid

FLAGS = {'status', 'disputed'}
YES = {'yes', 'true', 'disputed'}
NO = {'no', 'false', 'undisputed'}


def _flags(labels):
    # A summary-level annotation can support a document warning, but
    # must never be broadcast as a status on every line.
    return [i for i,(label,role) in enumerate(zip(labels,meanings.roles(tuple(labels))))
            if role in FLAGS or meanings._name(label) in
            {'invoicedisputestatus','linedisputed','itemdisputed','chargedisputed'}]


def _status(values):
    flags = {str(v).strip().lower() for v in values}
    if flags & YES:
        return 'reported' if flags <= YES else 'conflicting'
    return ''


def _nested(value):
    if isinstance(value, dict):
        values = tuple(value.values())
        yield _status(values[i] for i in _flags(value))
        for key, child in value.items():
            if isinstance(child, (dict,list)):
                yield from _nested(child)
            elif (key.strip().lower() in ('note', 'notes') and isinstance(child, str)
                  and len(child) <= tables.MAX_LENGTH and not tables.CONTROL.search(child)):
                # A note can report a dispute, never clear the entire document
                # or establish the disputed amount or its inclusion in a total.
                if any(kind == 'dispute' for kind, _ in text_notices.signals(child)):
                    yield 'reported'
    elif isinstance(value, list):
        for child in value:
            yield from _nested(child)


def _rows(sheets):
    for _, rows in sheets:
        positions = []
        for i, (_, row) in enumerate(rows):
            if i % 128 == 0:
                tables.checkpoint()
            # A vertical pair can have a status word which is itself a
            # recognized heading. Read the pair before testing for headers.
            if (len(row) >= 2 and not any(row[2:]) and
                    meanings._name(row[0]) in {'disputestatus','invoicedisputestatus','disputed','isdisputed'}
                    and row[1].strip().lower() in YES | NO):
                yield _status([row[1]])
                continue
            if positions and max(positions) < len(row):
                values = [row[j] for j in positions]
                if any(v.strip().lower() in YES | NO for v in values):
                    yield _status(values)
                    continue
            if any('disput' in c.lower() for c in row):
                flags = _flags(row)
                if flags:
                    positions = flags


def _structured(raw):
    def matrix():
        for index,record in tables._records(tables._decode(raw), depth=8):
            if index % 128 == 0:
                tables.checkpoint()
            if isinstance(record,dict) and record and all(
                    k == f'column{j}' and isinstance(v,str)
                    for j,(k,v) in enumerate(record.items(),1)):
                yield index, list(record.values())
            else:
                states.update(_nested(record))
    states = set()
    states.update(_rows([(1,matrix())]))
    return states


def notice(raw):
    """Only retry decoding after a refusal. Respect the shared parser limits."""
    try:
        if raw[:256].lstrip(b' \t\r\n\xef\xbb\xbf').startswith((b'{', b'[')):
            states = _structured(raw)
        else:
            states = set(_rows(tables.read(raw)))
    except (Invalid, ValueError, RecursionError):
        return ''
    if 'reported' in states:
        return 'reported'
    return 'conflicting' if 'conflicting' in states else ''
