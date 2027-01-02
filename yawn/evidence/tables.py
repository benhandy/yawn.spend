"""Bounded, in-memory table decoding. Cells are untrusted, never display text."""
from bisect import bisect_left
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
from time import monotonic
from datetime import datetime, timedelta
from decimal import Decimal, DecimalException
import csv
import io
import json
import re
import struct
from xml.etree import ElementTree as ET
import zipfile
import zlib


MAX_BYTES = 16_000_000
MAX_ROWS = 100_032  # room for headings and checks around 100,000 records
MAX_COLUMNS = 128
MAX_CELLS = 2_000_000
MAX_LENGTH = 4096
SIZE = 'Split the export into smaller tables with fewer rows and columns.'
FORMAT = 'Export the table as UTF-8 CSV, TSV, values-only XLSX or flat JSON.'
UNRECOGNIZED = ('We could not read this layout. For a bill, export itemized rows with amount and currency. '
                'Keep statement totals in the same workbook.')
VALUES = 'Remove formulas and external links. Export a values-only XLSX or CSV.'
CELL = 'Export each cell as a single plain value. Remove errors and unsupported cell formatting.'
VISIBLE = 'Unhide sheets, rows and columns and export all billing records together.'
MERGE = 'Unmerge cells and keep each heading and value in its own column.'
FLAT = 'Use flat JSON records with unique keys, one per line or in a rows array.'
CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u061c\u200b-\u200f'
                     r'\u202a-\u202e\u2060-\u206f\ud800-\udfff\ufeff]')


class Invalid(ValueError):
    """Only fixed remediation messages may cross the preview boundary."""


_aborted = ContextVar('import_disconnected', default=None)


class Disconnected(Exception):
    """The local client left. Do not reply or finish processing its upload."""


@contextmanager
def watching(aborted):
    token = _aborted.set(aborted)
    try:
        yield
    finally:
        _aborted.reset(token)


_limits = ContextVar('table_budget', default=None)


@contextmanager
def probe():
    """Only debit a speculative reader's expansion if its table is retained."""
    limits = _limits.get()
    trial = limits.copy() if limits else None
    token = _limits.set(trial)
    def retain():
        if limits:
            limits[1:] = trial[1:]
    try:
        yield retain
    finally:
        _limits.reset(token)


@contextmanager
def limited(seconds=20):
    """Share a cooperative deadline and expanded cell budget across one request."""
    token = _limits.set([monotonic() + seconds, MAX_CELLS, 32_000_000])
    try:
        yield
        checkpoint()
    finally:
        _limits.reset(token)


def checkpoint():
    aborted = _aborted.get()
    if aborted is not None and aborted():
        raise Disconnected
    state = _limits.get()
    if state and monotonic() > state[0]:
        raise TimeoutError('Split large files into smaller tables.')


def _check(ok, hint=FORMAT):
    if not ok:
        raise Invalid(hint)


def _validate(value):
    _check(len(value) <= MAX_LENGTH, 'Shorten long cells or remove unrelated text columns.')
    _check(not CONTROL.search(value), 'Remove hidden control characters and export as UTF-8.')
    if value.lstrip().startswith(('=', '@', '+', '-')):
        signed = r'[+-](?:[A-Z]{3} ?)?[0-9., %$€£¥\u00a0\u2009\u202f]+(?:[A-Z]{3}|[Ee][+-]?[0-9]+)?'
        _check(value.strip() == '-' or re.fullmatch(signed, value.strip()), VALUES)


class _Budget:
    """Count implied empty columns and repeated references to shared strings too."""
    def __init__(self):
        self.rows = self.cells = self.chars = 0
        self._text = {}

    def add(self, output, number, cells):
        self.rows += 1
        self.cells += len(cells)
        chars = sum(map(len, cells))
        self.chars += chars
        limits = _limits.get()
        if limits:
            if self.rows % 1024 == 1:
                checkpoint()
            limits[1] -= len(cells)
            limits[2] -= chars
            _check(min(limits[1:]) >= 0, SIZE)
        _check(self.rows <= MAX_ROWS and self.cells <= MAX_CELLS and
               len(cells) <= MAX_COLUMNS and self.chars <= 32_000_000, SIZE)
        # Count all occurrences against the expansion budget, even when
        # the text was validated before. Never coalesce Numeric and str.
        pool = self._text
        for i, value in enumerate(cells):
            if type(value) is str and len(value) <= 64:
                previous = pool.get(value)
                if previous is not None:
                    cells[i] = previous
                    continue
                if len(pool) < 2048:
                    pool[value] = value
            _validate(value)
        if any(value.strip() for value in cells):
            output.append((number, cells))


def _decode(data):
    if data.startswith((b'\xff\xfe', b'\xfe\xff')):
        return data.decode('utf-16')
    try:
        return data.decode('utf-8-sig')
    except UnicodeDecodeError:
        return data.decode('cp1252')


def _lines(text):
    for line in io.StringIO(text, newline=''):
        _check(len(line) <= MAX_COLUMNS * (2 * MAX_LENGTH + 4), SIZE)
        yield line


def _separator(text):
    # A title or an unquoted decimal comma can mislead a first-line guess.
    scores = {}
    for sep in (',', '\t', ';'):
        widths = Counter()
        reader = csv.reader(_lines(text), delimiter=sep, strict=True)
        try:
            for index, row in enumerate(reader):
                if len(row) > 1:
                    widths[len(row)] += 1
                if index >= 63:
                    break
        except csv.Error:
            pass
        if widths:
            scores[sep] = (sum(widths.values()), max(widths.values()))
    _check(scores)
    best = max(scores.values())
    _check(list(scores.values()).count(best) == 1,
           'Use one separator throughout the table and quote fields containing it.')
    return max(scores, key=scores.get)


def _csv(text):
    directive = re.match(r'(?i)sep=([,;\t])(?:\r\n?|\n)', text)
    sep = directive[1] if directive else _separator(text)
    reader = csv.reader(_lines(text), delimiter=sep, strict=True)
    if directive:
        next(reader)
    output, budget = [], _Budget()
    number = reader.line_num + 1
    for row in reader:
        budget.add(output, number, row)
        number = reader.line_num + 1
    return output


class Numeric(str):
    """Preserve an explicit machine decimal point in a typed cell."""

    def strip(self, chars=None):
        return type(self)(super().strip(chars))


class SheetNumber(Numeric):
    """A numeric worksheet cell, distinct from JSON decimals and free text."""


def _object(pairs):
    record = dict(pairs)
    _check(len(pairs) == len(record) <= MAX_COLUMNS, FLAT)
    return record


def _records(text, *, depth=3):
    # Bound container allocations *before* json.loads, including adversarial
    # scalar arrays and deeply nested input. The decoder checks actual syntax.
    stack, quoted, fields, objects = [], False, 0, 0
    for n, token in enumerate(re.finditer(r'"|\\.|[][{},]', text)):
        if not n % 4096:
            checkpoint()
        char = token[0]
        if char == '"':
            quoted = not quoted
        elif not quoted and char in ('[', '{'):
            objects += 1
            stack.append(1)
            _check(len(stack) <= depth and objects <= MAX_ROWS + 2, FLAT)
        elif not quoted and char in (']', '}'):
            _check(stack, FLAT)
            stack.pop()
        elif not quoted and char == ',':
            fields += 1
            _check(stack and fields <= MAX_CELLS, FLAT)
            stack[-1] += 1
            _check(stack[-1] <= MAX_ROWS, SIZE)

    def decode(raw):
        checkpoint()
        result = json.loads(raw, object_pairs_hook=_object, parse_float=Numeric,
                          parse_int=str, parse_constant=lambda _: _check(False, FLAT))
        checkpoint()
        return result

    try:
        records = decode(text)
    except json.JSONDecodeError:
        for i, line in enumerate(_lines(text), 2):
            _check(i <= MAX_ROWS, SIZE)
            if line.strip():
                yield i, decode(line)
        return
    if isinstance(records, dict):
        records = records['rows'] if set(records) == {'rows'} else [records]
    _check(isinstance(records, list) and len(records) < MAX_ROWS, FLAT)
    yield from enumerate(records, 2)


def _json(text):
    return _json_rows(_records(text), _Budget())


def _reserve_padding(count):
    """Charge implied blank cells before materializing a rectangular table."""
    limits = _limits.get()
    if limits:
        limits[1] -= count
        _check(limits[1] >= 0, SIZE)


def _json_rows(records, budget):
    """One table of flat JSON records, sharing the document expansion budget."""
    columns, output = {}, []
    start = budget.cells
    for number, record in records:
        _check(isinstance(record, dict) and record, FLAT)
        for key in record:
            _check(key.strip(), FLAT)
            columns.setdefault(key, len(columns))
        _check(len(columns) <= MAX_COLUMNS and
               start + (len(output) + 2) * len(columns) <= MAX_CELLS, SIZE)
        cells = [''] * len(columns)
        for key, value in record.items():
            _check(value is None or isinstance(value, (str, bool)), FLAT)
            if value is not None:
                cells[columns[key]] = str(value).lower() if isinstance(value, bool) else value
        _check(any(value.strip() for value in cells), FLAT)
        budget.add(output, number, cells)
    # Late keys widen earlier records. Count their implied blank cells
    # against the shared request limit before materializing padding.
    padding = len(output) * len(columns) - (budget.cells - start)
    _reserve_padding(padding)
    budget.cells += padding
    for n, (_, row) in enumerate(output):
        if not n % 2048:
            checkpoint()
        row.extend([''] * (len(columns) - len(row)))
    if output:
        header = []
        budget.add(header, 1, list(columns))
        return header + output
    return []


def read(data: bytes) -> list[tuple[int, list[tuple[int, list[str]]]]]:
    """One-based sheet and source row numbers. JSON reserves row 1 for keys."""
    _check(isinstance(data, bytes) and data)
    _check(len(data) <= MAX_BYTES, 'Split files larger than 16 MB before importing.')
    _check(not data.startswith((b'%PDF', b'\x89PNG', b'\xff\xd8', b'\xd0\xcf')), FORMAT)
    try:
        _check(data.count(b'PK\x01\x02') <= 256, SIZE)
        if data.startswith(b'PK\x03\x04'):
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                return _workbook(archive)
        text = _decode(data)
        rows = _json(text) if text.lstrip().startswith(('[', '{')) else _csv(text)
        _check(rows)
        return [(1, rows)]
    except (Invalid, TimeoutError):
        raise
    except (csv.Error, ValueError, RecursionError, ET.ParseError, LookupError, OSError,
            zipfile.BadZipFile, zlib.error, EOFError, struct.error, NotImplementedError,
            OverflowError, DecimalException):
        raise Invalid(FORMAT) from None


# Read the XML parts in memory. Never extract members, follow a URL or evaluate a
# formula. Bound even a forged member's decompression by requesting a finite size.
def _nodes(archive, name, root_tag=None):
    info = archive.getinfo(name)
    with archive.open(info) as source:
        data = source.read(info.file_size + 1)
    _check(len(data) == info.file_size and b'<!' not in data and b'\0' not in data, VALUES)
    # Only UTF-8 XML. Limit namespace expansion and tokens before parsing.
    _check(not re.search(rb'<[^<>]{16384}', data), SIZE)
    if data.startswith((b'<?xml', b'\xef\xbb\xbf<?xml')):
        declaration = data[:16384].partition(b'?>')[0]
        encoding = re.search(rb'''encoding\s*=\s*['"]([^'"]+)''', declaration)
        _check(not encoding or encoding[1].lower() in (b'utf-8', b'utf8'))
    stack, count, kept, names = [], 0, 0, set()
    stream = (archive.xml_events(data) if hasattr(archive, 'xml_events') else
              ET.iterparse(io.BytesIO(data), events=('start', 'end', 'start-ns')))
    for event, node in stream:
        if event == 'start-ns':
            _check(len(node[1]) <= 256, SIZE)
        elif event == 'start':
            # ElementTree retains distinct expanded names for the entire parse.
            names.add(node.tag)
            names.update(node.attrib)
            _check(len(names) <= 4096 and len(node.attrib) <= 128, SIZE)
            tag = node.tag.rsplit('}', 1)[-1]
            if not stack and root_tag:
                _check(tag == root_tag)
            _check(tag not in ('f', 'formula', 'calcChain', 'calculatedColumnFormula',
                               'totalsRowFormula', 'externalReference', 'externalLink',
                               'oleObject', 'ddeLink', 'connection'), VALUES)
            _check(node.get('TargetMode', 'Internal') == 'Internal', VALUES)
            if tag in ('Default', 'Override', 'Relationship'):
                kind = (node.get('ContentType', '') + node.get('Type', '')).lower()
                _check(not re.search('macro|vba|external|oleobject|activex|calcchain', kind), VALUES)
                _check(not re.search(r'[:\\]|^//', node.get('Target', '')), VALUES)
            count += 1
            if count % 4096 == 1:
                checkpoint()
            _check(len(stack) < 40 and count <= 4_000_000, SIZE)
            node.tag = tag
            stack.append(node)
            if tag in ('row', 'si'):
                _check(not kept)
                kept = len(stack)
                start = count
            if kept:
                _check(count - start <= 4096, SIZE)
        else:
            stack.pop()
            if kept and len(stack) >= kept:
                continue
            kept = 0
            yield stack[-1].tag if stack else None, node
            if stack:
                stack[-1].remove(node)
            node.clear()


def _index(value, limit):
    _check(isinstance(value, str) and re.fullmatch('[0-9]{1,8}', value))
    number = int(value)
    _check(number < limit, SIZE)
    return number


NUMBER_STYLE = ('A spreadsheet format may change the meaning of a number. '
                'Export plain numbers with currency and units in the table and dates as ISO dates.')
_BUILTIN = {**dict.fromkeys((0, 1, 2, 3, 4, 11, 12, 13, 37, 38, 39, 40, 48, 49), 'number'),
            **dict.fromkeys((14, 15, 16, 17, 22), 'date')}
_DECIMAL = re.compile(r'[#0]+(?:,[#0]+)*(?:\.[#0]+)?(?:[Ee][+-]0+)?')


def _format(code):
    """Classify display semantics before discarding anything in a number format."""
    # A trailing comma scales by 1,000. A quoted suffix can change both
    # denomination and basis. Accept only plain numeric sections or dates.
    if code.lower() in ('general', '@'):
        return 'number'
    if re.fullmatch(r'0(?:\.0+)?%', code):
        # This format does not alter plain labels. Never read numbers with it.
        return 'percent'
    parts = code.split(';')
    if parts[-1] == '@':
        parts.pop()
    if len(parts) == 1 and re.search('[yd]', parts[0], re.I):
        date = re.sub(r'^\[\$-[a-zA-Z0-9-]{1,16}\]', '', parts[0])
        date = re.sub(r'\\[-/.,: ]|"[-/.,: T]"|am/pm|ss\.0{1,6}', '', date, flags=re.I)
        if re.fullmatch(r'[-/.,: ymdhs]+', date, re.I) and re.search('[yd]', date, re.I):
            return 'date'
        return None
    if len(parts) > 3:
        return None
    for index, part in enumerate(parts):
        if index == 1:
            part = part.removeprefix('[Red]')
            if part.startswith('(') and part.endswith(')'):
                part = part[1:-1]
            elif part.startswith('-'):
                part = part[1:]
            else:
                return None
        if not _DECIMAL.fullmatch(part.removesuffix('_)').strip()):
            return None
    return 'number'


def _styles(archive):
    if 'xl/styles.xml' not in archive.namelist():
        return ['number']
    formats, bases, styles = {}, [], []
    for parent, node in _nodes(archive, 'xl/styles.xml', 'styleSheet'):
        if node.tag == 'numFmt':
            code = node.get('formatCode', '')
            _check(len(code) <= 1024, SIZE)
            # Conditional formats can supersede a cell's stored style.
            _check(parent == 'numFmts', NUMBER_STYLE)
            key = _index(node.get('numFmtId'), 65536)
            _check(key not in formats, NUMBER_STYLE)
            mode = _format(code)
            formats[key] = mode if key >= 164 or mode == _BUILTIN.get(key) else None
        elif node.tag == 'xf' and parent in ('cellStyleXfs', 'cellXfs'):
            number = _index(node.get('numFmtId', '0'), 65536)
            if parent == 'cellStyleXfs':
                bases.append(number)
            else:
                styles.append((number, node.get('xfId')))
            _check(max(len(bases), len(styles)) <= 65536, SIZE)
    # Resolve by ID after reading all definitions. Unused styles, including a
    # currency style in a template, cannot change a plain numeric cell.
    modes = {**_BUILTIN, **formats}
    result = []
    for number, base in styles:
        mode = modes.get(number)
        if base is not None:
            inherited = modes.get(bases[_index(base, len(bases))]) if bases else 'number'
            if inherited not in ('number', mode):
                mode = None
        result.append(mode)
    return result or ['number']


def _date(value, mac):
    _check(re.fullmatch(r'[0-9]{1,7}(?:\.[0-9]{1,20})?', value),
           'Export spreadsheet dates as ISO dates.')
    serial = Decimal(value)
    # Excel's 1900 calendar includes a nonexistent leap day.
    _check(mac or int(serial) not in (0, 60), 'Export spreadsheet dates as ISO dates.')
    epoch = datetime(1904, 1, 1) if mac else datetime(1899, 12, 31 if serial < 60 else 30)
    instant = epoch + timedelta(milliseconds=round(serial * 86_400_000))
    return instant.date().isoformat() if serial == int(serial) else instant.isoformat()


def _container(node):
    # Never silently drop mixed content around a value or rich-text run.
    _check(not (node.text or '').strip() and
           not any((part.tail or '').strip() for part in node), CELL)


def _literal(value):
    # Excel escapes can disguise controls, signs or units in the displayed text.
    _check(not re.search(r'_[xX][0-9a-fA-F]{4}_', value), CELL)
    return value


def _string(node):
    _container(node)
    if len(node) == 1 and node[0].tag == 't':
        _check(not len(node[0]), CELL)
        return _literal(node[0].text or '')
    parts = []
    for run in node:
        _check(run.tag == 'r' and [p.tag for p in run] in (['t'], ['rPr', 't']), CELL)
        _container(run)
        _check(not len(run[-1]), CELL)
        if len(run) == 2:
            _check(not any((p.text or '').strip() or (p.tail or '').strip()
                           for p in run[0].iter()), CELL)
        parts.append(run[-1].text or '')
    return _literal(''.join(parts))


def _cell(cell, shared, styles, mac, default='0'):
    kind = cell.get('t', 'n')
    _check(kind in ('n', 'b', 's', 'str', 'inlineStr', 'd'), CELL)
    _container(cell)
    _check(len(cell) <= 1 and (not len(cell) or
           cell[0].tag == ('is' if kind == 'inlineStr' else 'v')), CELL)
    if not len(cell):
        return ''
    mode = styles[_index(cell.get('s', default), len(styles))]
    if mode == 'percent':
        _check(kind == 'inlineStr' and _string(cell[0]).isalpha(), NUMBER_STYLE)
    _check(mode, NUMBER_STYLE)
    if kind == 'inlineStr':
        return _string(cell[0])
    _check(not len(cell[0]), CELL)
    value = cell[0].text or ''
    if kind == 'd':
        _check(re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T[0-9:.+Z-]+)?', value), CELL)
        try:
            datetime.fromisoformat(value)
        except ValueError:
            raise Invalid(CELL) from None
    if kind == 'str':
        # Some exporters write literals this way. _nodes rejects formulas
        # throughout the package. Preserve text for locale and sign checks.
        return _literal(value)
    if kind == 's':
        return shared[_index(value, len(shared))]
    if kind == 'b':
        _check(value in ('0', '1'))
        return 'true' if value == '1' else 'false'
    if kind == 'n' and value:
        if mode == 'date':
            return _date(value, mac)
        _check(re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?', value))
        return SheetNumber(value)
    return value


class _Worksheet(list):
    """Record a duplicated title without exposing or trusting the sheet name."""
    title_echo = False


def _column(letters):
    column = 0
    for letter in letters:
        column = column * 26 + ord(letter) - 64
    _check(0 < column <= MAX_COLUMNS, SIZE)
    return column


def _merge(rows, merged, ref):
    # A horizontal label can stay in its anchor. Never propagate it, or
    # accept a second stored value that Excel would conceal beneath it.
    match = re.fullmatch(r'([A-Z]{1,3})([1-9][0-9]{0,6}):([A-Z]{1,3})\2', ref)
    _check(match, MERGE)
    start, end = _column(match[1]), _column(match[3])
    number = int(match[2])
    index = bisect_left(rows, (number,))
    _check(start < end and index < len(rows) and rows[index][0] == number, MERGE)
    values = rows[index][1]
    _check(not any(values[start:end]), MERGE)
    mask = (1 << end) - (1 << (start - 1))
    _check((merged.get(number, 0) & mask) == 0, MERGE)
    merged[number] = merged.get(number, 0) | mask


def _sheet(archive, name, budget, shared, styles, mac, title):
    rows, last, found = _Worksheet(), 0, False
    columns, merged = {}, {}
    for parent, node in _nodes(archive, name, 'worksheet'):
        if node.tag in ('row', 'col'):
            _check(node.get('hidden', '0') in ('0', 'false'), VISIBLE)
            size = node.get('ht' if node.tag == 'row' else 'width')
            if size is not None:
                _check(re.fullmatch(r'[0-9]{1,6}(?:\.[0-9]{1,20})?', size) and Decimal(size) > 0, VISIBLE)
        if node.tag == 'sheetFormatPr':
            _check(node.get('zeroHeight', '0') in ('0', 'false'), VISIBLE)
        if parent == 'headerFooter':
            _check(not (node.text or '').strip(), VALUES)
        if node.tag == 'mergeCell':
            _check(found and parent == 'mergeCells', MERGE)
            _merge(rows, merged, node.get('ref', ''))
        if node.tag == 'col' and 'style' in node.attrib:
            start = _index(node.get('min'), 16385)
            end = _index(node.get('max'), 16385)
            _check(not found and 0 < start <= end, NUMBER_STYLE)
            for index in range(start-1, min(end, MAX_COLUMNS)):
                _check(index not in columns, NUMBER_STYLE)
                columns[index] = node.get('style')
        if node.tag == 'sheetData':
            _check(parent == 'worksheet' and not found)
            found = True
        if node.tag != 'row':
            _check(parent != 'sheetData' and node.tag != 'c')
            continue
        number = _index(node.get('r', str(last + 1)), 1_048_577)
        _check(parent == 'sheetData' and last < number)
        _container(node)
        cells = []
        for cell in node:
            _check(cell.tag == 'c')
            if 'r' in cell.attrib:
                match = re.fullmatch('([A-Z]{1,3})([0-9]{1,7})', cell.get('r'))
                _check(match and int(match[2]) == number)
                column = _column(match[1])
                _check(len(cells) < column, SIZE)
                cells.extend([''] * (column - len(cells) - 1))
            default = node.get('s', columns.get(len(cells), '0'))
            cells.append(_cell(cell, shared, styles, mac, default))
        budget.add(rows, number, cells)
        last = number
    _check(found)
    # A closed role can veto an unkeyed join. Never export the title or
    # treat its contents as proof of an invoice identity.
    rows.tab_title = title
    rows.tab_words = frozenset(re.findall('[A-Z]+', title.upper()))
    rows.tab_role = {
        'summary':'summary','invoice summary':'summary','invoice':'summary','statement':'summary',
        'items':'items','line items':'items','charges':'items','invoice lines':'items',
        'usage':'items','details':'items','itemized charges':'items',
    }.get(' '.join(title.casefold().split()))
    rows.title_echo = bool(rows and rows[0] == (1, [title]))
    return rows


def _workbook(archive):
    entries = archive.infolist()
    _check(len(entries) <= 256 and sum(e.file_size for e in entries) <= 64_000_000, SIZE)
    _check(sum(e.compress_size for e in entries) <= MAX_BYTES, SIZE)
    names = set()
    for item in entries:
        name = item.filename
        _check(name.casefold() not in names and item.orig_filename == name and
               not name.startswith('/') and '\\' not in name and '..' not in name.split('/'))
        names.add(name.casefold())
        _check(not re.search(r'comment|drawing|media/|chart|pivot', name, re.I), VALUES)
        _check(not name.casefold().startswith(('xl/macrosheets/', 'xl/externallinks/',
                                              'xl/embeddings/', 'xl/activex/')), VALUES)
        _check(not item.flag_bits & 1 and item.compress_type in (0, 8), VALUES)
        _check(item.is_dir() or name.endswith(('.xml', '.rels')) or
               re.fullmatch(r'xl/media/[^/]+\.(?:png|jpeg|jpg|gif)', name, re.I), VALUES)
    sheets, titles, links, shared, mac = [], [], {}, [], False
    workbook = 'xl/workbook.xml'
    relationships = 'xl/_rels/workbook.xml.rels'
    for _, node in _nodes(archive, relationships, 'Relationships'):
        if node.tag == 'Relationship':
            key = node.get('Id')
            _check(key and key not in links)
            target, kind = node.get('Target', ''), node.get('Type', '')
            links[key] = target, kind
            if kind.endswith('/sharedStrings'):
                _check(target in ('sharedStrings.xml', '/xl/sharedStrings.xml') and
                       'xl/sharedStrings.xml' in archive.namelist(), CELL)
            if kind.endswith('/styles'):
                _check(target in ('styles.xml', '/xl/styles.xml') and
                       'xl/styles.xml' in archive.namelist(), NUMBER_STYLE)
    for parent, node in _nodes(archive, workbook, 'workbook'):
        if node.tag == 'workbookPr':
            flag = node.get('date1904', '0')
            _check(flag in ('true', 'false', '1', '0'))
            mac = flag in ('true', '1')
        if node.tag == 'sheet':
            _check(parent == 'sheets')
            _check(node.get('state', 'visible') == 'visible', VISIBLE)
            name = _literal(node.get('name', '')).casefold()
            _check(not re.search(r'(?<![a-z])(?:(?:usd?[ _-]*)?cents?|micros?|minor[ _-]*units?|hundreds?|thousands?|millions?|'
                                 r'budget|forecast|projected|estimates?|list[ _-]*prices?|planned|draft|'
                                 r'unbilled|excluded?|disputed?|non[ _-]*billable|unpaid|ignore|unapplied|written[ _-]*off|'
                                 r'paid[ _-]+in[ _-]+full|no[ _-]+payment[ _-]+due|on[ _-]+hold|do[ _-]+not[ _-]+pay|'
                                 r'debt[ _-]+forgiven|duplicate[ _-]+charges|charges?[ _-]+waived|reversed|refunded|'
                                 r'preliminary|fictitious|'
                                 r'provisional|unapproved|void(?:ed)?|cancell?ed|pro[ _-]*forma)(?![a-z])|[¢%]', name),
                   'A sheet title may change the scale or basis. Put explicit units and terms in the table.')
            key = node.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
            target, kind = links[key]
            _check(not kind or kind.endswith('/worksheet'))
            path = target[1:] if target.startswith('/') else 'xl/' + target
            _check(re.fullmatch(r'xl/worksheets/[^/]+\.xml', path) and path not in sheets)
            sheets.append(path)
            titles.append(node.get('name', ''))
    _check(0 < len(sheets) <= 16, 'Export up to 16 worksheet tabs per file.')
    strings = 'xl/sharedStrings.xml'
    if strings in archive.namelist():
        for parent, node in _nodes(archive, strings, 'sst'):
            if node.tag == 'si':
                _check(parent == 'sst', CELL)
                value = _string(node)
                _check(len(shared) < 500_000 and len(value) <= MAX_LENGTH, SIZE)
                shared.append(value)
    styles = _styles(archive)
    # Check secondary parts, including sheet relationships, before returning any data.
    used = {workbook, relationships, strings, 'xl/styles.xml', *sheets}
    for name in archive.namelist():
        if name not in used and name.endswith(('.xml', '.rels')):
            for _, node in _nodes(archive, name):
                _check(node.tag != 'worksheet',
                       'Export all worksheets together with their original workbook links.')
    budget = _Budget()
    result = [(i, _sheet(archive, name, budget, shared, styles, mac, titles[i-1]))
              for i, name in enumerate(sheets, 1)]
    _check(any(rows for _, rows in result))
    return result
