"""Closed daily charges only. Reuse the local readers without opening a demo session."""
from datetime import date
import csv
import re

from evidence import tables
from evidence.ingest import money
from operations import utc
from pilot.export_advice import advice
from opportunities import drivers, intake

MAX_BYTES = 1_000_000
MAX_ROWS = 500
FORMAT = 'Choose a UTF-8 CSV or one values-only XLSX worksheet.'
HEADINGS = 'Use exactly four headings in row 1. Include date, provider, amount and currency once each.'
LIMIT = 'Use 1 to 500 daily charge rows, plus an optional final Total row.'
# A daily export has no ledger roles. Never infer a signed payment or
# count an apparent summary as if it were another provider.
RESERVED = re.compile(
    r'(?<![a-z])(?:totals?|sub[ ._-]*totals?|payments?|paid|credits?|refunds?|'
    r'rebates?|discounts?|balance|adjustments?|tax(?:es)?|vat|gst|remittances?|'
    r'amount due|carryover)(?![a-z])', re.I)
# Also catch common spreadsheet labels without spaces. No name classifier
# can replace the uploader's confirmation of line roles and units.
COMPACT = re.compile(
    r'(?:grand|invoice|charges?|period|daily|net|gross|overall|services?|currency|costs?)totals?|'
    r'total(?:charges?|costs?|amount|spend|due|payments?|credits?|tax)|all(?:providers|vendors)|'
    r'(?:applied|prior|previous|invoice)(?:payment|credit)|payment(?:applied|received)|'
    r'credit(?:memo|note|applied)|(?:opening|closing|prior|previous)balance|amount(?:paid|due)',
    re.I)


class Hold(ValueError):
    """Only fixed remediation, row numbers and checked figures can cross this boundary."""


CHARGE_TABS = ('charges', 'daily charges', 'sheet1')


def _read(raw, extension, workbook_reader=tables.read, titles=CHARGE_TABS):
    if not raw or extension not in ('csv', 'xlsx'):
        raise Hold(FORMAT)
    if len(raw) > MAX_BYTES:
        raise Hold('Choose a file of at most 1,000,000 bytes.')
    if extension == 'csv':
        reader = csv.reader(intake.lines(raw.decode('utf-8')), strict=True)
        header = next(reader, [])
        if reader.line_num != 1 or len(header) != 4:
            raise Hold(advice(header, HEADINGS))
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
            sheets = workbook_reader(raw)
    except KeyError:  # A required workbook part or relationship was missing.
        raise Hold(FORMAT) from None
    if len(sheets) != 1:
        raise Hold('Choose a daily charge export with just one worksheet.')
    _, sheet = sheets[0]
    if sheet.tab_title.casefold() not in titles:
        detail = advice(sheet[0][1] if sheet else [], 'Use a single Charges tab with daily charges in major units.')
        raise Hold('Check the worksheet scope. ' + detail)
    if len(sheet) > MAX_ROWS + 2:
        raise Hold(LIMIT)
    for expected, (number, values) in enumerate(sheet, 1):
        # When date is the last column, XLSX writers may omit the blank
        # control date. Only the explicit final Total can pass with a blank.
        if expected == len(sheet) and expected > 1 and len(values) == 3:
            values.append('')
        if expected == number == 1 and len(values) != 4:
            raise Hold(advice(values, HEADINGS))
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


def parse(raw: bytes, extension: str, *, workbook_reader=tables.read, titles=CHARGE_TABS) -> dict:
    """Minimize a preview to exact daily charges, coordinates and one optional control."""
    try:
        header, records = _read(raw, extension, workbook_reader, titles)
        labels = [intake.ALIASES.get(intake.header(label)) for label in header]
        if set(labels) != set(intake.FIELDS):
            raise Hold(advice(header, HEADINGS))
        order = [labels.index(field) for field in intake.FIELDS]
        rows = [[str(row[i]) for i in order] for row in records]
        control = None
        if rows and rows[-1][:2] == ['', 'Total']:
            control = len(rows) + 1
            _, _, printed, currency = rows.pop()
        if not 1 <= len(rows) <= MAX_ROWS:
            raise Hold(LIMIT)
        for number, (_, provider, _, _) in enumerate(rows, 2):
            if RESERVED.search(provider) or COMPACT.fullmatch(re.sub(r'[ ._-]', '', provider)):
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
                raise Hold(f'Total row {control} disagrees with the charges. '
                           f'The export shows {currency} {_amount(printed)}. '
                           f"The rows add to {currency} {_amount(summary['total'])}. "
                           'Check for omitted, repeated or rounded amounts before saving.')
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


def _window(period):
    charges = [(r['date'], r['provider'], r['amount'], period['currency']) for r in period['rows']]
    summary = _summary(charges)
    return {k: summary[k] for k in ('start', 'end', 'days', 'currency', 'total', 'providers')}


def _one(window):
    providers = window['providers']
    lead = providers[0]
    name, amount = lead['name'], lead['amount']
    ties = sum(p['amount'] == amount for p in providers)
    price = f"{window['currency']} {_amount(amount)}"
    if amount == '0':
        finding = f'The export records {price} in charges.'
        step = 'Confirm the export covers all billed accounts and includes the full period.'
    else:
        if ties > 1:
            finding = f'{ties} providers tie for the largest expense at {price} each.'
        else:
            finding = f'{name} accounts for {price} of the recorded spend.'
        peak = max(lead['entries'], key=lambda r: money(r['amount'], aggregate=True))
        step = (f"Check {name} on {peak['date']} against the statement. "
                f"The export shows {window['currency']} {_amount(peak['amount'])} that day.")
    return dict(finding=finding, next_step=step, change='',
                drivers=[dict(provider=p['name'], before='', after=_amount(p['amount']), change='')
                         for p in providers])


def _signed(value):
    return ('+' if value != '0' and not value.startswith('-') else '') + _amount(value)


def _delta(row):
    raw = row['delta']
    amount = money(raw.removeprefix('-'), aggregate=True)
    return -amount if raw.startswith('-') else amount


def _all_pairs(before, after, name):
    """Only accepted files retain all daily rows. Summary previews remain bounded."""
    def observations(period):
        start = date.fromisoformat(period['start'])
        amounts = {}
        for row in period['rows']:
            if row['provider'] == name:
                day = row['date']
                amounts[day] = amounts.get(day, 0) + money(row['amount'])
        by_offset = {(date.fromisoformat(d) - start).days: (d, value)
                     for d, value in amounts.items()}
        return start, {name: (sum(amounts.values()), by_offset)}

    earlier, left = observations(before)
    later, right = observations(after)
    return drivers.explain(right, left, later, earlier)['rows'][0]['pairs']


def _step(lead, currency, match):
    name = lead['name']
    if lead['prior'] is None or lead['now'] is None:
        return f'{name} appears in just one export. Check account filters and aliases before inferring a change.'
    same_direction = [pair for pair in lead['pairs'] if _delta(pair) * _delta(lead) > 0]
    if same_direction:
        pair = max(same_direction, key=lambda r: abs(_delta(r)))
        match.update(provider=name, earlier=pair['earlier'], later=pair['date'],
                     change=_signed(pair['delta']))
        return (f"Check {name} usage and rates on {pair['date']} against {pair['earlier']}. "
                f"The change for {name} on those dates was {currency} {_signed(pair['delta'])}.")
    return f'Compare {name} usage and contract rates for these periods to investigate the difference.'


def review(period, other=None, *, include_match=False):
    """Review accepted projections. The caller must obtain matching-scope confirmation."""
    try:
        if other is None:
            return _one(_window(period))
        before, after = sorted((period, other), key=lambda p: p['start'])
        earlier, current = _window(before), _window(after)
        movement = intake.period(dict(kind='period', earlier=earlier, current=current,
                                      sameScope=True), utc().date())
    except intake.Invalid as error:
        raise Hold(str(error)) from None

    rows = movement['rows']
    if len({row['name'].casefold() for row in rows}) != len(rows):
        raise Hold('Check provider aliases. Use consistent capitalization across both files.')

    unit = current['currency']
    net = movement['delta']
    # Start with the largest contributor in the direction of the net change.
    # When spend is flat, show the largest increase and retain every offset.
    falling = net.startswith('-')

    def importance(row):
        delta = _delta(row)
        direction = -delta if falling else delta
        return (direction <= 0, -abs(delta), row['name'])

    rows.sort(key=importance)
    lead = rows[0]
    # A large difference need not be among the eight largest charges on both sides.
    if lead['prior'] is not None and lead['now'] is not None and not movement['weekdayShift']:
        lead['pairs'] = _all_pairs(before, after, lead['name'])
    match = {}
    if net == '0':
        if movement['increases'] == '0':
            finding = 'Recorded spend is flat.'
            absent = next((r for r in rows if r['prior'] is None or r['now'] is None), None)
            if absent:
                step = _step(absent, unit, match)
            else:
                finding += ' Provider totals also stayed the same.'
                step = 'Check the daily rows for timing differences before assuming usage stayed flat.'
        else:
            finding = (f"Spend stayed flat. Increases of {unit} {_amount(movement['increases'])} "
                       'were fully offset by decreases.')
            step = _step(lead, unit, match)
    else:
        direction = 'fell' if falling else 'rose'
        finding = f"Recorded spend {direction} by {unit} {_amount(net.removeprefix('-'))}."
        ties = sum(r['delta'] == lead['delta'] for r in rows)
        amount = f"{unit} {_signed(lead['delta'])}"
        if ties > 1:
            finding += f' {ties} providers tied as the main drivers at {amount} each.'
        else:
            finding += f" {lead['name']} contributed {amount}."
        step = _step(lead, unit, match)
    result = dict(finding=finding, next_step=step, change=_signed(net),
                drivers=[dict(provider=r['name'], change=_signed(r['delta']),
                              before='Absent' if r['prior'] is None else _amount(r['prior']),
                              after='Absent' if r['now'] is None else _amount(r['now']))
                         for r in rows])
    # Use the exact pair behind the narrative. A day can include several
    # postings, so never pass off one row as the whole day's movement.
    if include_match and match:
        sources = [[r for r in bill['rows'] if r['provider'] == match['provider'] and r['date'] == day]
                   for bill, day in ((before, match['earlier']), (after, match['later']))]
        if all(len(rows) == 1 for rows in sources):
            result['match'] = dict(match, rows=[rows[0] for rows in sources])
    return result
