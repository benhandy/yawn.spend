"""Independent, document-level notices. No identity or amount is inferred."""
from . import meanings, tables
from .charges import Invalid

FLAGS = {'status', 'disputed'}
YES = {'yes', 'true', 'disputed'}
NO = {'no', 'false', 'undisputed'}


def _status(values):
    flags = {str(v).strip().lower() for v in values}
    if flags & YES:
        return 'reported' if flags <= YES else 'conflicting'
    return ''


def _nested(value):
    if isinstance(value, dict):
        roles = meanings.roles(tuple(value))
        yield _status(v for k,v in zip(roles,value.values()) if k in FLAGS)
        for child in value.values():
            if isinstance(child, (dict,list)):
                yield from _nested(child)
    elif isinstance(value, list):
        for child in value:
            yield from _nested(child)


def _rows(sheets):
    for _, rows in sheets:
        positions = []
        for i, (_, row) in enumerate(rows):
            if i % 128 == 0:
                tables.checkpoint()
            if not positions or any('disput' in c.lower() for c in row):
                roles = meanings.roles(tuple(row))
                if FLAGS.intersection(roles):
                    if len(row) == 2 and roles[0] in FLAGS and not roles[1]:
                        yield _status([row[1]])
                        continue
                    positions = [j for j,r in enumerate(roles) if r in FLAGS]
                    continue
            if positions and max(positions) < len(row):
                yield _status(row[j] for j in positions)


def notice(raw):
    """Only retry decoding after a refusal. Respect the shared parser limits."""
    try:
        if raw[:256].lstrip(b' \t\r\n\xef\xbb\xbf').startswith((b'{', b'[')):
            states = set(s for _,record in tables._records(tables._decode(raw), depth=5)
                         for s in _nested(record))
        else:
            states = set(_rows(tables.read(raw)))
    except (Invalid, ValueError, RecursionError):
        return ''
    return 'reported' if 'reported' in states else 'conflicting' if 'conflicting' in states else ''
