"""Fictional daily exports with independently calculated totals and offsets."""
from io import BytesIO
import unittest
from zipfile import ZipFile

from pilot.finance import Hold, parse

HEADER = 'date,provider,amount,currency\n'
FIRST = '2025-01-01,Quartz,0.100000000001,USD\n'
SECOND = '2025-01-02,Flint,0.2,USD\n'
CONTROL = ',Total,0.300000000001,USD\n'


def csv_period(records):
    return parse((HEADER + records).encode(), 'csv')


def workbook(*, title='Charges', formula='', second=False):
    out = BytesIO()
    xml = '<workbook xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
    sheets = f'<sheet name="{title}" r:id="a"/>'
    links = '<Relationship Id="a" Target="worksheets/sheet1.xml"/>'

    def row(*values):
        return '<row>' + ''.join(f'<c t="str"><v>{v}</v></c>' if isinstance(v, str)
                                 else f'<c>{formula}<v>{v}</v></c>' for v in values) + '</row>'

    rows = row('Currency', 'Date', 'Amount', 'Provider')
    rows += row('USD', '2025-01-01', 100, 'Quartz') + row('USD', '', 100, 'Total')
    with ZipFile(out, 'w') as target:
        if second:
            sheets += '<sheet name="Other" r:id="b"/>'
            links += '<Relationship Id="b" Target="worksheets/sheet2.xml"/>'
            target.writestr('xl/worksheets/sheet2.xml', '<worksheet><sheetData/></worksheet>')
        target.writestr('xl/workbook.xml', f'{xml}<sheets>{sheets}</sheets></workbook>')
        target.writestr('xl/_rels/workbook.xml.rels', f'<Relationships>{links}</Relationships>')
        target.writestr('xl/worksheets/sheet1.xml', f'<worksheet><sheetData>{rows}</sheetData></worksheet>')
    return out.getvalue()


class Intake(unittest.TestCase):
    def test_exact_twelve_places_and_optional_control(self):
        source = FIRST + SECOND
        reported, checked = csv_period(source), csv_period(source + CONTROL)
        self.assertEqual(reported['total'], '0.300000000001')
        self.assertEqual(reported, dict(checked, control=None, checked=False))
        self.assertEqual((checked['checked'], checked['control']), (True, 4))
        self.assertEqual(checked['rows'][1], dict(date='2025-01-02', number=3, amount='0.20', provider='Flint'))

    def test_checked_worksheet(self):
        result = parse(workbook(), 'xlsx')
        self.assertEqual((result['format'], result['control'], result['total']), ('XLSX', 3, '100.00'))
        self.assertEqual(result['rows'], [dict(date='2025-01-01', provider='Quartz', amount='100.00', number=2)])

    def test_values_only_one_unambiguous_worksheet(self):
        for raw in (workbook(formula='<f>private</f>'), workbook(title='Payments'),
                    workbook(second=True), b'PK\x03\x04unreadable', HEADER.encode()):
            with self.subTest(), self.assertRaises(Hold) as caught:
                parse(raw, 'xlsx')
            self.assertNotIn('private', str(caught.exception))

    def test_corrections(self):
        for rows, reason in [
            (FIRST + SECOND + ',Total,0.30,USD', 'disagrees'),
            (FIRST + SECOND + CONTROL.replace('USD', 'EUR'), 'currency'),
            (FIRST + SECOND.replace('USD', 'EUR'), 'currencies'),
            (FIRST + FIRST, 'Duplicate'),
            (FIRST + SECOND.replace('01-02', '01-03'), 'Missing charges for 2025-01-02'),
            (FIRST + SECOND.replace('Flint', 'quartz'), 'capitalization'),
            (FIRST.replace('2025', '9999'), 'completed'),
            (FIRST.replace('Quartz', 'Grand Total'), 'summary'),
            (FIRST.replace('Quartz', 'Payment'), 'adjustment'),
            (FIRST.replace('Quartz', 'Quarterly credit'), 'adjustment'),
            (FIRST.replace('Quartz', 'private@private'), 'alias'),
            (FIRST.replace('0.1', '-0.1'), 'nonnegative'),
            (FIRST.replace('0.1', '0.11'), 'decimal'),
            (FIRST + '\n' + SECOND, 'columns'),
            (FIRST * 502, '500'),
        ]:
            with self.subTest(reason=reason), self.assertRaisesRegex(Hold, reason) as caught:
                csv_period(rows)
            self.assertNotIn('private', str(caught.exception))

    def test_file_and_schema(self):
        for raw in (b'x' * 1_000_001, b'\xff', b'{}', workbook(),
                    (HEADER.replace('provider', 'cost') + FIRST).encode(),
                    (HEADER.replace('amount', 'cents') + FIRST).encode()):
            with self.subTest(), self.assertRaises(Hold):
                parse(raw, 'csv')
