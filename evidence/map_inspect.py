"""Geometry-only inspection for tables that have no safe financial reading.

The only output is a source projection with no selectable financial roles.
There is deliberately no path from these cells to settlement.
"""
import re

from . import charges, map_grid, tables
from .charges import require

_NUMBER = re.compile(r'^(?:[A-Z]{3} +)?[-+(£€¥$0-9.,]*[0-9][0-9.,)]*$')


class _Page:
    def __init__(self):
        self.rows = []
        self.parts = []
        self.size = 0
        self.cells = 0

    def section(self, number):
        self.rows = []
        self.parts.append(self.rows)

    def add(self, role, location, value):
        self.row({0:value},lambda _:location)

    def row(self, cells, loc):
        self.size += sum(map(len,cells.values()))
        self.cells += len(cells)
        require(self.cells<=1800 and self.size<=90_000 and len(self.rows)<600, tables.SIZE)
        self.rows.append((cells,{i:loc(i) for i in cells}))


def _project(parts):
    areas, context = [], []
    for page in parts:
        i = 0
        while i < len(page):
            cells, locations = page[i]
            i += 1
            indices = list(cells)
            # A heading candidate has no numeric fields. Its extent stops
            # on any shape change. Unplaced rows remain in the source list.
            if (2<=len(cells)<=24 and not any(_NUMBER.fullmatch(v) for v in cells.values())
                    and len(areas)<12 and i<len(page)):
                start = i
                while i<len(page):
                    values, _ = page[i]
                    if (values.keys()!=cells.keys() or not any(_NUMBER.fullmatch(v) for v in values.values())
                            or map_grid._field(next(iter(values.values()))) in map_grid._CONTROL):
                        break
                    i+=1
                if i>start:
                    areas.append(dict(title=locations[indices[0]], columns=list(cells.values()),
                        records=[[v[j] for j in indices] for v,_ in page[start:i]],
                        locations=[[loc[j] for j in indices] for _,loc in page[start:i]],
                        options=[],note='Ask for a labeled line cost and a separate invoice total.'))
                    continue
            context.extend((locations[j],cells[j]) for j in indices)
    if areas:
        return [], areas, context


def inspect(raw):
    if raw.lstrip().startswith((b'%PDF',b'<')):
        return None
    page = _Page()
    if raw.startswith(b'PK'):
        map_grid._sheets(raw,page)
    else:
        text=tables._decode(raw)
        page.section(1)
        if text.lstrip().startswith(('[','{')):
            # Flat JSON only. Never stringify embedded objects as source values.
            names=None
            for k,record in tables._records(text,depth=5):
                require(isinstance(record,dict) and record and
                        all(isinstance(v,(str,bool)) or v is None for v in record.values()),tables.FLAT)
                for key in record:
                    tables._validate(key)
                if not names:
                    names=list(record)
                    page.row(dict(enumerate(names)),lambda j:f'Record {k-1} · Key {j+1}')
                require(list(record)==names,tables.FLAT)
                fields={i:str(v) for i,v in enumerate(record.values()) if v is not None}
                for v in fields.values():
                    tables._validate(v)
                if fields:
                    page.row(fields,lambda j:f'Record {k-1} · Field {j+1}')
        else:
            map_grid._scan(page,map_grid._delimited(text),
                           lambda pos,i:f'Record {pos[0]} · {charges.letter(i)} · line {pos[1]}')
    return _project(page.parts)
