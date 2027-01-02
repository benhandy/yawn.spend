"""Physical cells for local review. A failed parse never returns a partial page."""
import re
from dataclasses import dataclass

from . import map_grid, map_native, tables
from .charges import require


@dataclass(frozen=True)
class Cell:
    text: str
    source: str


class Capture:
    """Collect typed values, original addresses and sheet boundaries before assigning roles."""
    kind = ''
    found = True
    capture_titles = True

    def __init__(self):
        self.pages = []
        self.size = self.count = 0

    def section(self, number):
        self.pages.append([])

    def add(self, role, location, value):
        # Even conventional tab titles stay in scope, even on otherwise empty sheets.
        self.row({0: value}, lambda _: location)

    def row(self, values, locate):
        self.count += len(values)
        self.size += sum(map(len, values.values()))
        require(self.count <= 1800 and self.size <= 90000 and len(self.pages[-1]) < 600, tables.SIZE)
        require(not any(tables.CONTROL.search(v) for v in values.values()), tables.VALUES)
        self.pages[-1].append({k: Cell(v, locate(k)) for k,v in values.items()})

    def finish(self):
        return self.pages


def capture(raw):
    if raw.lstrip().startswith((b'%PDF', b'<', b'[', b'{')):
        return []
    source = Capture()
    if not raw.startswith(b'PK'):
        text = tables._decode(raw)
        if re.search(r'(?m)^(?:From|To|Subject|Content-Type|MIME-Version):',text,re.I):
            return []
        if ('|' in text or not re.search(r'[,;\t]',text)) and map_native.scan(raw, source):
            return source.pages
    return map_grid.parse(raw,grid=source)


def sections(page):
    """Split an adjacent summary only across a genuine blank gutter.

    No columns are dropped. A right-hand control also needs an explicit
    heading. Anything crossing the gutter stays in the main stream.
    """
    main, side = [], []
    split = None
    for row in page:
        keys = list(row)
        if split is None and len(keys)>=4:
            pivot = keys[-2]
            if (pivot > keys[-3]+1 and
                    row[pivot].text.casefold() in ('settlement','invoice summary','summary') and
                    row[keys[-1]].text.casefold() in ('value','amount')):
                split = pivot
        if split is not None and split-1 not in row:
            left = {k:v for k,v in row.items() if k < split}
            right = {k:v for k,v in row.items() if k >= split}
            if left:
                main.append(left)
            if right:
                side.append(right)
        else:
            main.append(row)
    return main, side


class Horizontal(dict):
    """A logical row whose physical columns are records, not price roles."""


def orient(rows):
    """Read an explicitly labelled horizontal price schedule.

    Transpose four complete roles together. Leave incomplete or competing
    rows intact for the ordinary coverage checks. Retain physical addresses.
    """
    from . import teach_columns
    i = 0
    while i < len(rows):
        block = rows[i:i+4]
        first = rows[i]
        if (len(block) == 4 and len(first) >= 3 and
                all(list(r) == list(first) for r in block)):
            labels = {j: next(iter(r.values())).text for j, r in enumerate(block)}
            roles = teach_columns.heading(labels)
            if roles == {'service': 0, 'qty': 1, 'rate': 2, 'amount': 3}:
                for column in first:
                    yield Horizontal({j: r[column] for j, r in enumerate(block)})
                i += 4
                continue
        yield first
        i += 1
