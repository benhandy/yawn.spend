"""Feed a whole plain-text statement to the mapping grid, retaining source spans."""
import re

from . import map_grid, tables, text_notices
from .charges import require


_GAP = re.compile(r' {2,}')
_LAYOUT = 'Keep each value under its heading. Separate the totals from the unit prices.'
# Leave markup, mail envelopes and quoted or delimited records to their readers.
_OTHER = re.compile(r'[<>";]|(?<![0-9]),|,(?![0-9])|'
                    r'^[ ]*(?:from|to|subject|mime-version|content-type|received):', re.M | re.I)


def _single(line):
    """A single space only separates a known label from a compact value."""
    if len(line) > 160:
        return None
    # One token, or a currency marker and a number. Do not walk back
    # through an arbitrary sentence looking for a prefix.
    for match in reversed(list(re.finditer(r' |(?<=#)(?=\S)', line))[-2:]):
        label, value = line[:match.start()], line[match.end():]
        role = map_grid._field(label)
        if role not in map_grid._SINGLE:
            continue
        if role == 'currency' and re.fullmatch('[A-Z]{3}', value):
            return match.span()
        if role in ('invoice', 'account', 'date', 'period') and re.fullmatch(
                r'(?=.*[0-9])[A-Za-z0-9_.-]+', value):
            return match.span()
        if role in map_grid._CONTROL and re.fullmatch(
                r'(?=.*[0-9])[-−+($£€¥A-Z0-9.,) ]+', value):
            return match.span()
    return None


def _separators(raw):
    """Only literal tabs or pipes assert the positions of empty fields."""
    if '\t' in raw or '|' in raw:
        delimiter = '\t' if '\t' in raw else '|'
        require(not ('\t' in raw and '|' in raw), _LAYOUT)
        return delimiter, [m.span() for m in re.finditer(re.escape(delimiter), raw)]
    line = raw.strip()
    left = len(raw) - len(raw.lstrip())
    if line.count(':') == 1 and not line.startswith(':') and not line.endswith(':'):
        index = raw.index(':')
        return ':', [(index, index+1)]
    gaps = [(left+m.start(), left+m.end()) for m in _GAP.finditer(line)]
    if gaps:
        return 'gap', gaps
    if pair := _single(line):
        start, end = pair
        return 'single', [(left+start, left+end)]
    return '', []


def _row(grid, number, raw, budget):
    delimiter, separators = _separators(raw)
    require(len(separators) < tables.MAX_COLUMNS, tables.SIZE)
    cells, locations, parts = {}, {}, []
    offset = 0
    for index, (end, following) in enumerate(separators + [(len(raw), len(raw))]):
        part = raw[offset:end]
        parts.append(part)
        value = part.strip()
        if value:
            require(not _GAP.search(value), _LAYOUT)
            start = offset + len(part) - len(part.lstrip())
            cells[index] = value
            locations[index] = f'Line {number} · {start+1}–{start+len(value)}'
        offset = following
    require(cells, _LAYOUT)
    budget.add([], number, parts)

    if grid.kind in ('item', 'controls') and 'qty' in grid.fields:
        amount = grid.fields['amount']
        if delimiter == ':' and map_grid._field(cells[0]) in map_grid._CONTROL:
            # A compact standalone pair has its own explicit label. Never
            # promote a value visually padded under a quantity or rate.
            prefix = parts[1][:len(parts[1]) - len(parts[1].lstrip())]
            require(amount > 0 and prefix in ('', ' '), _LAYOUT)
            cells[amount] = cells.pop(1)
            locations[amount] = locations.pop(1)
        elif delimiter in ('gap', 'single') and len(cells) < len(grid.names):
            require(map_grid._field(cells[0]) not in map_grid._CONTROL, _LAYOUT)

    def locate(index):
        require(index in locations, _LAYOUT)
        return locations[index]

    grid.row(cells, locate)


def scan(raw: bytes, grid: map_grid._Grid) -> bool:
    """Consume plain text once. Discard the grid if it has no item heading."""
    text = text_notices.decode(raw)
    if not text or _OTHER.search(text) or not re.search(r'[:|\t]| {2,}', text):
        return False
    budget = tables._Budget()
    grid.section(1)
    for number, line in enumerate(text.splitlines(), 1):
        require(number <= 8192 and len(line) <= tables.MAX_LENGTH, tables.SIZE)
        if not number % 128:
            tables.checkpoint()
        if line.strip():
            _row(grid, number, line, budget)
    return grid.found
