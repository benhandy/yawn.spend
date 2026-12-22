"""Local, bounded visual projection. A column pick never filters the ledger."""
from hashlib import sha256
import re

from . import map_grid as grid, tables
from .charges import require

# Whole headings only. Ambiguous units, list prices and estimates are not
# candidates. An unfamiliar column must still describe a monetary posting.
_COST = re.compile(
    r'(?:(?:actual|current|service|net|usage|metered|extended|consumption|billed|'
    r'final|posted|line|item|row|ai|resource|workload|total|billable|incurred|'
    r'customer|processing|platform|payable|charged|billing|excl tax) ){0,3}'
    r'(?:cost|spend|amount|charges?|fee|expense|debit|outlay|expenditure|billed)'
    r'(?: billed| charged| incurred| payable| posted)?', re.I)



def propose(cells):
    """One recognizable service column and a single defensible money column."""
    roles = {i:grid._field(v) for i,v in cells.items()}
    missing = [i for i,role in roles.items() if not role]
    if len(missing) != 1 or 'service' not in roles.values() or 'amount' in roles.values():
        return None
    column = missing[0]
    label = cells[column]
    if len(label)>64 or not _COST.fullmatch(' '.join(label.replace('_',' ').split())):
        return None
    # Delegate checks for every other column to the ordinary grid grammar.
    match = grid._heading({**cells, column:'Line amount'})
    if match and match[0]=='item':
        return match


class Regions(grid._Grid):
    """Collect header and body coordinates during the complete grid pass."""

    def __init__(self):
        super().__init__()
        self.regions = []
        self.current = None
        self.excerpts = []
        self.size = 0
        self.count = 0

    def heading(self, cells):
        return grid._heading(cells) or propose(cells)

    def start(self, kind, fields, names, loc):
        super().start(kind, fields, names, loc)
        self.current = None
        if kind != 'item':
            return
        if self.regions and self.header == names and self.item_sheet == self.sheet:
            self.current = self.regions[0]
            self.current['note'] = 'Repeated headings count once.'
            return
        require(len(names)<=24 and len(self.regions)<12, tables.SIZE)
        slot = list(names).index(fields['amount'])
        self.current = dict(title=loc(fields['amount']), columns=list(names.values()),
                            records=[], locations=[], options=[], slot=slot,
                            note='')
        self.regions.append(self.current)

    def row(self, cells, loc):
        self.count += 1
        self.size += sum(map(len,cells.values()))
        require(self.count<=600 and self.size<=180_000, tables.SIZE)
        self.excerpts.append((loc(next(iter(cells))), ' · '.join(cells.values())))
        super().row(cells,loc)

    def data(self,cells,loc):
        begin = len(self.rows)
        matched = super().data(cells,loc)
        if self.current and any(r[0]=='item' for r in self.rows[begin:]):
            if self.excerpts and self.excerpts[-1][0] == loc(next(iter(cells))):
                self.excerpts.pop()
            self.current['records'].append([cells.get(i,'') for i in self.names])
            self.current['locations'].append([loc(i) if i in cells else '' for i in self.names])
        return matched

    def result(self, rows):
        regions = [r for r in self.regions if r['records']]
        if not regions or not rows or len(rows)>600 or sum(len(s) for r in rows for s in r)>180_000:
            return None
        if any(tables.CONTROL.search(s) for r in rows for s in r):
            return None
        if not self.excerpts:
            self.excerpts = [(loc, f'{label} · {v}') for role,loc,v,label,_ in rows
                             if role not in ('item','rate','qty','header')]
        # A repeated, identical heading shares one question. Distinct tables
        # cannot be combined merely because the sets of columns resemble one another.
        captions = [r[2] for r in rows if r[0]=='caption']
        if len(captions)==1:
            regions[0]['caption'] = captions[0]
        if len(captions)<=1 and len(regions)==1 and any(r[0]=='item' for r in rows):
            table = regions[0]
            table['options'] = [dict(column=table['slot'],id=0,
                                     hint='Use the whole line cost, including all units.')]
            # No names, hashes of private text, invoice values or currency codes.
            # A hint can only emphasize the same valid option on a fresh parse.
            roles = [grid._field(name) or 'candidate' for name in table['columns']]
            structure = [roles, list(dict.fromkeys(r[0] for r in rows)), table['slot']]
            table['shape'] = sha256(repr(structure).encode()).hexdigest()
        return rows, regions, self.excerpts


def discover(raw):
    """Re-use the bounded file readers and preserve evidence outside the table."""
    if raw.lstrip().startswith((b'%PDF',b'<')):
        return None
    g = Regions()
    try:
        rows = grid.parse(raw,grid=g)
        if rows:
            return g.result(rows)
    except (ValueError, ArithmeticError, RecursionError):
        pass
    if raw.lstrip().startswith((b'PK', b'{', b'[')):
        return None
    from . import map_native
    g = Regions()
    if map_native.scan(raw,g):
        return g.result(g.finish())
