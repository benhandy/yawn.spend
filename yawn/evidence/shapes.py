"""Extract lossless table blocks before assigning financial roles.

Block titles and cells are untrusted source material. Never return them in a
preview. The original worksheet coordinates (logical rows for JSON) survive
blank rows and page breaks. No value is filled down, inferred or deduplicated.
"""
from dataclasses import dataclass
from itertools import chain, zip_longest
import re

from . import tables


@dataclass(frozen=True, slots=True)
class Block:
    sheet: int
    title: str
    header: tuple[str, ...]
    rows: list[tuple[int, tuple[str, ...]]]
    parent: bool = False


class _Unsupported(Exception):
    """Another reader may understand this document, but never return a subset."""


def _require(condition):
    if not condition:
        raise _Unsupported


def _header(values):
    labels = tuple(value.strip() for value in values)
    distinct = {label.casefold() for label in labels if label}
    _require(labels and len(distinct) == len(labels))
    return labels


# A nested array is a separate table. In particular, an arbitrary sibling array
# cannot be discarded or interpreted as invoice lines based on its contents.
_COLLECTIONS = {'items', 'lineitems', 'lines', 'invoicelines', 'details', 'charges',
                'transactions', 'usage', 'usageschedule', 'rows', 'entries'}


def _flat(records):
    for number, record in records:
        _require(isinstance(record, dict) and record)
        _require(not any(isinstance(value, (dict, list)) for value in record.values()))
        yield number, record


def _json(raw):
    text = tables._decode(raw)
    _require(text.lstrip().startswith(('[', '{')))
    records = tables._records(text, depth=5)
    first = next(records, None)
    _require(first and isinstance(first[1], dict))
    number, record = first
    budget = tables._Budget()

    def matrix(sheet, title, source, parent=False):
        rows = tables._json_rows(_flat(source), budget)
        _require(rows)
        header = _header(rows[0][1])
        del rows[0]
        for i, (row, cells) in enumerate(rows):
            if not i % 1024:
                tables.checkpoint()
            rows[i] = row, tuple(cells)
        return Block(sheet, title, header, rows, parent)

    title = ''
    if set(record) == {'invoice'} and isinstance(record['invoice'], dict):
        title, record = 'invoice', record['invoice']
        _require(next(records, None) is None)
    collections = [key for key, value in record.items() if isinstance(value, list)]
    if not collections and not title:
        return [matrix(1, '', chain((first,), records))]

    # There is exactly one parent. Do not broadcast its values into the child
    # table or overwrite an explicit (possibly contradictory) child reference.
    _require(len(collections) == 1 and next(records, None) is None)
    key = collections[0]
    tables._validate(key)
    _require(re.sub(r'[ _-]', '', key.casefold()) in _COLLECTIONS)
    fields = {name: value for name, value in record.items() if name != key}
    return [matrix(1, title, [(number, fields)], parent=True),
            matrix(2, key, enumerate(record[key], 2))]


_CAPTION = re.compile(r'(?:(?:billing|invoices?|transactions?) )?'
                      r'(?:export|report|register)', re.I | re.ASCII)
_GENERATED = re.compile(r'(?:generated|exported)(?: on| at)?[: ]+'
                        r'[0-9]{4}-[0-9]{2}-[0-9]{2}(?:[ T][0-9]{2}:[0-9]{2}'
                        r'(?::[0-9]{2})?(?:Z| UTC|[+-][0-9]{2}:[0-9]{2})?)?', re.I | re.ASCII)
_PAGE = re.compile(r'page +([1-9][0-9]{0,5})(?: +of +([1-9][0-9]{0,5}))?', re.I | re.ASCII)
_FRAGMENT = re.compile(r'(?:id|number|no\.?|type|date|start|end|period|currency|name|description|'
                       r'status|amount|quantity|rate|cost|price|total|paid|due|balance|'
                       r'(?:[A-Z]{3} )?(?:cents|minor units))', re.I | re.ASCII)


def _compose(upper, lower):
    """Require evidence of vertical fragments. Never spread labels sideways."""
    combined, pairs = [], 0
    for top, bottom in zip_longest(upper, lower, fillvalue=''):
        top, bottom = top.strip(), bottom.strip()
        if top and bottom:
            if not _FRAGMENT.fullmatch(bottom):
                return None
            pairs += 1
        label = ' '.join(filter(None, (top, bottom)))
        if not label or any(char.isdigit() for char in label):
            return None
        combined.append(label)
    if pairs >= 2 and (pairs >= 3 or len(set(upper)) < len(upper) or '' in upper
                       or '' in lower or len(upper) != len(lower)):
        for label in combined:
            tables._validate(label)
        return combined


def _page(cells):
    if cells and cells[0].lstrip().startswith(('P', 'p')) and not any(cells[1:]):
        return _PAGE.fullmatch(cells[0].strip())


def _sheet(sheet, rows, remaining):
    title = getattr(rows, 'tab_title', '')
    tables._validate(title)
    pos, pages = 0, None
    while pos < min(len(rows), 8):
        cells = rows[pos][1]
        label = ' '.join(cells).strip()
        marker = _page(cells)
        if marker:
            _require(marker[1] == '1')
            pages = int(marker[2]) if marker[2] else None
            pos += 1
            break
        if not (_GENERATED.fullmatch(label) or
                (not any(cells[1:]) and _CAPTION.fullmatch(label))):
            break
        pos += 1

    _require(pos + 1 < len(rows))
    first = rows[pos][1]
    combined = _compose(first, rows[pos + 1][1])
    header = _header(combined or first)
    original = [first, rows[pos + 1][1]] if combined else [first]
    pos += len(original)
    body, page, has_data, check = [], 1, False, 0
    width = len(header)
    while pos < len(rows):
        if pos >= check:
            tables.checkpoint()
            check = pos + 1024
        number, cells = rows[pos]
        marker = _page(cells)
        if marker:
            _require(int(marker[1]) == page + 1)
            if marker[2]:
                _require(pages in (None, int(marker[2])))
                pages = int(marker[2])
            pos += 1
            _require(pos < len(rows) and rows[pos][1] == first)
            cells = first
        if cells == first:
            _require(has_data and pos + len(original) < len(rows))
            _require(all(rows[pos + i][1] == part for i, part in enumerate(original)))
            page += 1
            pos += len(original)
            has_data = False
            continue
        if len(cells) == width:
            values = tuple(cells)
        elif len(cells) < width:
            missing = width - len(cells)
            remaining -= missing
            tables._check(remaining >= 0, tables.SIZE)
            tables._reserve_padding(missing)
            values = tuple(cells) + ('',) * missing
        else:
            _require(not any(cells[width:]))
            values = tuple(cells[:width])
        body.append((number, values))
        has_data = True
        pos += 1
    _require(has_data and pages in (None, page))
    return Block(sheet, title, header, body), remaining


def read(raw: bytes, sheets) -> list[Block] | None:
    """Use decoded sheets, or pass None for a JSON document or record stream.

    A nested document has two logical sheets, parent first. Unsupported shapes
    yield None. Decoder limits, cancellation and unsafe inputs remain errors.
    """
    tables.checkpoint()
    tables._check(isinstance(raw, bytes) and raw)
    tables._check(len(raw) <= tables.MAX_BYTES, tables.SIZE)
    try:
        if sheets is None:
            return _json(raw)
        blocks = []
        remaining = tables.MAX_CELLS - sum(len(row) for _, rows in sheets for _, row in rows)
        for sheet, rows in sheets:
            block, remaining = _sheet(sheet, rows, remaining)
            blocks.append(block)
        return blocks or None
    except _Unsupported:
        return None
    except (tables.Invalid, TimeoutError):
        raise
    except (ValueError, RecursionError):
        raise tables.Invalid(tables.FORMAT) from None
