"""Read a single classified invoice from decoded JSON or a contiguous record stream."""
from . import classified, tables
from .charges import require
from .folio import key

_ISSUE = 'Keep one invoice header, one item collection and its own settlement together.'
_HEAD = {'header', 'metadata', 'identity', 'accountinfo', 'invoiceheader'}
_TAIL = {'summary', 'totals', 'balance', 'footer', 'payment', 'settlement', 'invoicetotals'}
_DOC = {'invoice', 'statement', 'bill', 'document'}
_COLLECTION = {'items', 'lines', 'charges', 'records', 'usage', 'lineitems', 'entries',
               'rows', 'detail', 'services', 'invoicelines', 'invoiceitems'}
_TAG = {'type', 'recordtype', 'kind', 'event', 'rowtype', 'object', 'categoryname',
        'section', 'entity', 'recordkind'}
_WRAPPER = {'data', 'payload', 'attributes', 'fields', 'record', 'values'}
_EVENTS = (_HEAD | _DOC | {'issued', 'meta', 'account'},
           {'item', 'line', 'charge', 'entry', 'usage', 'lineitem', 'cost', 'detail'},
           _TAIL | {'closed', 'total'})


def _candidate(obj, discriminator=None):
    # The decoder already bounds depth. Inspect unknown containers too so an
    # unsupported wrapper around classified items cannot fall through silently.
    if isinstance(obj, dict):
        if classified.candidate([k for k in obj if k != discriminator]):
            return True
        obj = obj.values()
    elif not isinstance(obj, list):
        return False
    tables.checkpoint()
    return any(_candidate(v) for v in obj if isinstance(v, (list, dict)))


def _pairs(obj, path):
    tables.checkpoint()
    require(isinstance(obj, dict) and obj, _ISSUE)
    names = set()
    for i, (label, value) in enumerate(obj.items(), 1):
        require(len(label) <= 64, _ISSUE)
        tables._validate(label)
        name = key(label)
        require(name and name not in names, _ISSUE)
        names.add(name)
        loc = f'{path}, field {i}'
        if not isinstance(value, (list, dict)):
            require(isinstance(value, str), _ISSUE)
            tables._validate(value)
        yield label, value, loc


def _envelope(obj, path, fields, sections):
    """Follow exactly one branch to the rows. Only flat controls may be siblings."""
    branch = None
    for label, value, loc in _pairs(obj, path):
        name = key(label)
        if isinstance(value, list):
            require(name in _COLLECTION and branch is None and value, _ISSUE)
            branch = value, loc
        elif isinstance(value, dict):
            if name in _HEAD | _TAIL or (name in _DOC and all(isinstance(v, str) for v in value.values())):
                group = 'summary' if name in _TAIL else 'header'
                require(group not in sections, _ISSUE)
                sections.add(group)
                if group == 'summary':
                    require('flat controls' not in sections, _ISSUE)
                _controls(value, loc, fields, group == 'header')
            else:
                require(branch is None and name in _DOC | {'billing', 'data', 'response',
                                                           'details', 'sections', 'services'}, _ISSUE)
                if name in _DOC | {'data', 'response'}:
                    require(len(obj) == 1, _ISSUE)
                branch = value, loc
        else:
            require(classified.control(label) and value.strip(), _ISSUE)
            if classified.control(label) not in classified.IDENTITY:
                require('summary' not in sections, _ISSUE)
                sections.add('flat controls')
            fields.append((label, value, loc))
    require(branch, _ISSUE)
    value, loc = branch
    if isinstance(value, list):
        for i, row in enumerate(value, 1):
            yield row, f'{loc}, item {i}'
    else:
        yield from _envelope(value, loc, fields, sections)


def _controls(obj, path, fields, identity):
    for label, value, loc in _pairs(obj, path):
        role = classified.control(label)
        require(role and (role in classified.IDENTITY) == identity and
                isinstance(value, str) and value.strip(), _ISSUE)
        fields.append((label, value, loc))


def _stream(records, fields):
    """The first record fixes the discriminator and payload for the whole stream."""
    require(len(records) >= 2, _ISSUE)
    tag = wrapper = None
    item_tag = None
    for i, (number, obj) in enumerate(records):
        path = f'Record {number - 1}'
        group = 0 if i == 0 else 2 if i == len(records) - 1 else 1
        require(isinstance(obj, dict) and obj, _ISSUE)
        if i == 0:
            for label in obj:
                require(len(label) <= 64, _ISSUE)
                tables._validate(label)
            tags = [k for k in obj if key(k) in _TAG]
            require(len(tags) <= 1, _ISSUE)
            tag = tags[0] if tags else None
            wrapped = [k for k, v in obj.items() if isinstance(v, dict)]
            if wrapped:
                wrapper = wrapped[0]
                require(key(wrapper) in _WRAPPER, _ISSUE)
        if tag:
            event = obj.get(tag)
            require(isinstance(event, str) and len(event) <= 64, _ISSUE)
            if group == 2 and key(event) in _EVENTS[1]:
                group = 1
            require(key(event) in _EVENTS[group], _ISSUE)
            tables._validate(event)
            if group == 1:
                require(item_tag is None or item_tag == event, _ISSUE)
                item_tag = event
            obj = {k: v for k, v in obj.items() if k != tag}
            if not wrapper:
                path += ', excluding record type'
        if wrapper:
            require(set(obj) == {wrapper}, _ISSUE)
            path += ', payload'
            obj = obj[wrapper]
        if not tag and group == 2 and isinstance(obj, dict) and classified.candidate(list(obj)):
            group = 1
        if group == 1:
            yield obj, path
        else:
            _controls(obj, path, fields, group == 0)


def extract(records):
    # A stream's discriminator (for example type=line) describes a
    # record, not the financial category of the line inside it.
    discriminator = None
    if len(records) > 1 and isinstance(records[0][1], dict):
        discriminator = next((k for k, v in records[0][1].items()
                              if key(k) in _TAG and isinstance(v, str) and key(v) in _EVENTS[0]), None)
    if not any(_candidate(obj, discriminator) for _, obj in records):
        return None
    fields, headers, rows = [], [], []
    optional = None
    items = (_stream(records, fields) if len(records) > 1 else
             _envelope(records[0][1], 'Record 1', fields, set()))
    for obj, path in items:
        row = {}
        for label, value, loc in _pairs(obj, path):
            require(isinstance(value, str), _ISSUE)
            row[label] = value, loc
        if not headers:
            headers = list(row)
            require(classified.candidate(headers), _ISSUE)
        else:
            # A note may be absent rather than explicitly empty. Only
            # this one non-monetary field may vary across line schemas.
            added = row.keys() - set(headers)
            if added:
                require(not optional and len(added) == 1 and classified.roles(list(added)) == ['status'], _ISSUE)
                optional = next(iter(added))
                headers.append(optional)
                for previous in rows:
                    tables.checkpoint()
                    previous.append(('', 'No item status supplied'))
            missing = set(headers) - row.keys()
            if missing:
                require(len(missing) == 1 and classified.roles(list(missing)) == ['status'], _ISSUE)
                optional = next(iter(missing))
                row[optional] = '', path
        require((len(rows) + 1) * len(headers) <= tables.MAX_CELLS, tables.SIZE)
        rows.append([row[k] for k in headers])
    roles = [classified.control(label) for label, _, _ in fields]
    require(rows and len(roles) == len(set(roles)), _ISSUE)
    return classified.build(fields, headers, rows)
