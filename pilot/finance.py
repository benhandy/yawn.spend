"""Closed daily charges only. Reuse the local readers without opening a demo session."""
import csv
import re

from evidence import tables
from evidence.ingest import display, money
from operations import utc
from opportunities import intake

MAX_BYTES = 1_000_000
MAX_ROWS = 500
FORMAT = 'Choose a UTF-8 CSV or one values-only XLSX worksheet.'
HEADINGS = 'Use exactly four headings in row 1. Include date, provider, amount and currency once each.'
LIMIT = 'Use 1 to 500 daily charge rows, plus an optional final Total row.'
# A daily export has no ledger roles. Never infer a signed payment or
# count an apparent summary as if it were another provider.
RESERVED = re.compile(
    r'(?<![a-z])(?:totals?|sub[ ._-]*totals?|payments?|paid|credits?|refunds?|'
    r'rebates?|discounts?|balance|adjustments?|tax|amount due|carryover)(?![a-z])', re.I)


class Hold(ValueError):
    """Only fixed remediation, row numbers and checked figures can cross this boundary."""


def _read(raw, extension):
    if not raw or extension not in ('csv', 'xlsx'):
        raise Hold(FORMAT)
    if len(raw) > MAX_BYTES:
        raise Hold('Choose a file of at most 1,000,000 bytes.')
    if extension == 'csv':
        reader = csv.reader(intake.lines(raw.decode('utf-8')), strict=True)
        header = next(reader, [])
        if reader.line_num != 1 or len(header) != 4:
            raise Hold(HEADINGS)
        rows = []
        for row in intake.records(reader, 4):
            if len(rows) >= MAX_ROWS + 1:
                raise Hold(LIMIT)
            rows.append(row)
        return header, rows

    if not raw.startswith(b'PK\x03\x04'):
        raise Hold(FORMAT)
    try:
        with tables.limited():
            sheets = tables.read(raw)
    except KeyError:  # A required workbook part or relationship was missing.
        raise Hold(FORMAT) from None
    if len(sheets) != 1:
        raise Hold('Choose a daily charge export with just one worksheet.')
    _, sheet = sheets[0]
    if sheet.tab_title.casefold() not in ('charges', 'daily charges', 'sheet1'):
        raise Hold('Check the worksheet scope. Use a single Charges tab with daily charges in major units.')
    if len(sheet) > MAX_ROWS + 2:
        raise Hold(LIMIT)
    for expected, (number, values) in enumerate(sheet, 1):
        if number != expected or len(values) != 4:
            raise Hold(f'Check row {expected}. Remove blank rows and use exactly four columns.')
    return sheet[0][1], [cells for _, cells in sheet[1:]]


def _amount(value):
    """Render at least two places without rounding away smaller differences."""
    whole, _, fraction = value.partition('.')
    return f"{whole}.{fraction.rstrip('0').ljust(2, '0')}"


def _summary(rows):
    columns = dict(zip(intake.FIELDS, range(4)))
    summary = intake.charges(columns, rows, utc().date(), budget=None, details=True)
    if 'gaps' in summary:
        first = summary['gaps']['ranges'][0][0]
        raise Hold(f'Missing charges for {first}. Include every day. Enter zero only if you verified no spend.')
    return summary


def parse(raw: bytes, extension: str) -> dict:
    """Minimize a preview to exact daily charges, coordinates and one optional control."""
    try:
        header, records = _read(raw, extension)
        labels = [intake.ALIASES.get(intake.header(label)) for label in header]
        if set(labels) != set(intake.FIELDS):
            raise Hold(HEADINGS)
        order = [labels.index(field) for field in intake.FIELDS]
        rows = [[str(row[i]) for i in order] for row in records]
        control = None
        if rows and rows[-1][:2] == ['', 'Total']:
            control = len(rows) + 1
            _, _, printed, currency = rows.pop()
        if not 1 <= len(rows) <= MAX_ROWS:
            raise Hold(LIMIT)
        for number, (_, provider, _, _) in enumerate(rows, 2):
            if RESERVED.search(provider):
                raise Hold(f'Row {number} looks like a summary or adjustment. Use charges only. '
                           'Only the last row may say Total, with its date blank.')

        summary = _summary(rows)
        if control is not None:
            if currency != summary['currency']:
                raise Hold(f'Check the currency on Total row {control}. It must match the charges.')
            try:
                expected = money(printed, aggregate=True)
            except ValueError:
                raise Hold(f'Use a plain, nonnegative decimal on Total row {control}.') from None
            if expected != money(summary['total'], aggregate=True):
                raise Hold(f'Total row {control} disagrees with the charges. Check for omitted, '
                           'repeated or rounded amounts before saving.')
    except UnicodeError:
        raise Hold(intake.ENCODING) from None
    except csv.Error:
        raise Hold(intake.CSV) from None
    except TimeoutError:
        raise Hold('The check timed out. Try a smaller export.') from None
    except (intake.Invalid, tables.Invalid) as error:
        raise Hold(FORMAT if str(error) == tables.FORMAT else str(error)) from None

    return dict(start=summary['start'], end=summary['end'], currency=summary['currency'],
                total=_amount(summary['total']), checked=control is not None, control=control,
                format=extension.upper(),
                rows=[dict(number=i, date=day, provider=name, amount=_amount(value))
                      for i, (day, name, value, _) in enumerate(rows, 2)])
