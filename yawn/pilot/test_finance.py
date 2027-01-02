"""Fictional daily exports with independently calculated totals and offsets."""
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from random import Random
import unittest
from zipfile import ZipFile

from pilot.finance import Hold, parse, review

HEADER = 'date,provider,amount,currency\n'
FIRST = '2025-01-01,Quartz,0.100000000001,USD\n'
SECOND = '2025-01-02,Flint,0.2,USD\n'
CONTROL = ',Total,0.300000000001,USD\n'


def csv_period(records):
    return parse((HEADER + records).encode(), 'csv')


def workbook(*, title='Charges', formula='', second=False, date_last=False):
    out = BytesIO()
    xml = '<workbook xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
    sheets = f'<sheet name="{title}" r:id="a"/>'
    links = '<Relationship Id="a" Target="worksheets/sheet1.xml"/>'

    def row(*values):
        return '<row>' + ''.join(f'<c t="str"><v>{v}</v></c>' if isinstance(v, str)
                                 else f'<c>{formula}<v>{v}</v></c>' for v in values) + '</row>'

    if date_last:
        rows = row('Currency', 'Amount', 'Provider', 'Date')
        rows += row('USD', 100, 'Quartz', '2025-01-01') + row('USD', 100, 'Total')
    else:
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
        self.assertEqual(result, parse(workbook(date_last=True), 'xlsx'))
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

    def test_dated_summary_or_payment_is_never_a_second_charge(self):
        for label in ('GrandTotal', 'InvoiceTotal', 'All providers', 'All vendors', 'PaymentApplied',
                      'CreditMemo', 'Remittance', 'Taxes', 'VAT', 'GST', 'Total_charges'):
            with self.subTest(label=label), self.assertRaisesRegex(Hold, 'summary'):
                csv_period(FIRST + FIRST.replace('Quartz', label))

    def test_file_and_schema(self):
        for raw in (b'x' * 1_000_001, b'\xff', b'{}', workbook(),
                    (HEADER.replace('provider', 'cost') + FIRST).encode(),
                    (HEADER.replace('amount', 'cents') + FIRST).encode()):
            with self.subTest(), self.assertRaises(Hold):
                parse(raw, 'csv')


def day(number, **charges):
    return csv_period(''.join(f'2025-01-{number:02d},{name},{value},USD\n' for name, value in charges.items()))


class Reviews(unittest.TestCase):
    def test_largest_observed_movement_can_be_outside_top_charge_days(self):
        def bill(start, low):
            return csv_period(''.join(
                f'{start + timedelta(days=i)},Quartz,{low if i == 9 else 900+i},USD\n'
                for i in range(14)))
        first = date(2025, 1, 1)
        a = bill(first, '1')
        b = bill(first + timedelta(days=14), '701.000000000001')
        match = review(b, a, include_match=True)['match']
        self.assertEqual(match['change'], '+700.000000000001')
        self.assertEqual([r['number'] for r in match['rows']], [11, 11])
        self.assertNotIn('match', review(a, bill(first + timedelta(days=15), '701'), include_match=True))
        self.assertEqual(review(bill(first, '701'), bill(first + timedelta(days=14), '1'),
                                include_match=True)['match']['change'], '-700.00')

    def test_concentration_does_not_claim_movement(self):
        result = review(csv_period(FIRST + SECOND))
        self.assertEqual(result['change'], '')
        self.assertIn('Flint accounts for USD 0.20', result['finding'])
        self.assertIn('2025-01-02', result['next_step'])
        self.assertIn('tie', review(day(1, Pine=5, Ash=5))['finding'])
        self.assertIn('USD 0.00', review(day(1, Pine=0))['finding'])

    def test_net_and_driver_order_are_independent_of_input_order(self):
        earlier = day(1, Pine=100, Ash=200, Cedar=80)
        later = day(8, Pine=250, Ash=150, Cedar=70)
        result = review(later, earlier)
        self.assertEqual(result, review(earlier, later))
        self.assertEqual(result['change'], '+90.00')
        self.assertEqual(result['drivers'], [
            dict(provider='Pine', before='100.00', after='250.00', change='+150.00'),
            dict(provider='Ash', before='200.00', after='150.00', change='-50.00'),
            dict(provider='Cedar', before='80.00', after='70.00', change='-10.00')])
        self.assertIn('2025-01-08', result['next_step'])
        self.assertIn('2025-01-01', result['next_step'])

    def test_same_day_rows_and_shifted_weekdays(self):
        early = csv_period('2025-01-01,Pine,1,USD\n2025-01-01,Pine,3,USD')
        self.assertIn('USD 4.00', review(early)['next_step'])
        self.assertNotIn('2025-', review(early, day(9, Pine=5))['next_step'])

    def test_decline_is_not_a_savings_claim(self):
        result = review(day(1, Pine=100, Elm=20), day(8, Pine=20, Elm=35))
        self.assertEqual((result['change'], result['drivers'][0]['change']), ('-65.00', '-80.00'))
        self.assertIn('fell', result['finding'])
        self.assertNotIn('sav', result['finding'])

    def test_trillionth_change_near_limit(self):
        before = day(1, Pine='999999999999999.000000000001', Ash='999999999999999')
        after = day(8, Pine='999999999999999', Ash='999999999999999')
        self.assertEqual(review(before, after)['change'], '-0.000000000001')

    def test_absent_provider_is_distinct_from_measured_zero(self):
        result = review(day(1, Pine=0), day(8, Elm=20))
        elm, pine = result['drivers']
        self.assertEqual((elm['before'], pine['before'], pine['after']), ('Absent', '0.00', 'Absent'))
        self.assertIn('just one', result['next_step'])
        self.assertIn('just one', review(day(1, Pine=0), day(8, Elm=0))['next_step'])

    def test_offset_flat_and_tied_drivers(self):
        prior = day(1, Pine=20, Elm=20)
        self.assertIn('offset', review(prior, day(8, Pine=10, Elm=30))['finding'])
        self.assertIn('same', review(prior, day(8, Pine=20, Elm=20))['finding'])
        self.assertIn('tied', review(prior, day(8, Pine=10, Elm=10))['finding'])

    def test_holds(self):
        prior = day(1, Pine=100)
        for other, reason in [
            (prior, 'overlap'),
            (day(8, PINE=100), 'capitalization'),
            (csv_period('2025-01-08,Pine,100,EUR'), 'same currency'),
            (csv_period(FIRST.replace('01-01', '01-08') + SECOND.replace('01-02', '01-09')), 'number of calendar days'),
        ]:
            with self.subTest(reason=reason), self.assertRaisesRegex(Hold, reason):
                review(prior, other)

    def test_two_hundred_shuffled_pairs_against_independent_decimal_ledgers(self):
        rng = Random(696)

        def period(length, offset):
            rows, ledger = [], {}
            for day_number in range(length):
                stamp = date(2024, 1, 1) + timedelta(days=offset + day_number)
                for name in rng.sample('ABCDE', rng.randint(1, 4)):
                    amount = Decimal(rng.randint(0, 10**17)) / Decimal(10**12)
                    ledger[name] = ledger.get(name, 0) + amount
                    rows.append(f'{stamp},{name},{amount:.12f},USD\n')
            rng.shuffle(rows)
            total = sum(ledger.values())
            result = csv_period(''.join(rows) + f',Total,{total:.12f},USD\n')
            self.assertEqual(Decimal(result['total']), total)
            return result, ledger

        for index in range(200):
            with self.subTest(pair=index):
                length = rng.randint(1, 25)
                earlier, before = period(length, 0)
                later, after = period(length, 35)
                result = review(later, earlier)
                self.assertEqual(result, review(earlier, later))
                self.assertEqual(Decimal(result['change']), sum(after.values()) - sum(before.values()))
                self.assertEqual(
                    {d['provider']: Decimal(d['change']) for d in result['drivers']},
                    {k: after.get(k, 0) - before.get(k, 0) for k in before.keys() | after.keys()})
