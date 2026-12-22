"""Replay customer decisions using the actual import boundary."""
from pathlib import Path
import unittest

from test_table_review import view


EXAMPLES = Path(__file__).resolve().parents[1] / 'examples' / 'mapping'
SIMPLE = b'Invoice number,RM-32\nCurrency,USD\nTask,Work value\nCompute,40\nStorage,10\nInvoice total,50\nAmount due,50'
PAID = SIMPLE.replace(b'Amount due,50', b'Receipt ID,R-721\nPayment received,-10\nAmount due,40')


def teach(raw):
    v = view(raw)
    if 'mapOffer' in v:
        v = view(raw, v['mapOffer'])
        for _ in range(10):
            if v['mapping']['stage'] != 'teach':
                break
            v = view(raw, v['mapping'], [0])
    return v


class Teaching(unittest.TestCase):
    def blocked(self, raw):
        result = teach(raw)
        self.assertFalse(result['trust']['checkedBalance'])
        self.assertFalse(result['trust']['paymentAuthorized'])

    def test_workbook_coverage_and_wrong_receipt(self):
        raw = (EXAMPLES / 'july.xlsx').read_bytes()
        m = teach(raw)['mapping']
        self.assertEqual([q['role'] for q in m['taught']], ['title', 'amount'])
        locations = [c['source'] for c in m['coverage']]
        self.assertEqual(len(locations), len(set(locations)))
        wrong, right = [i for i,r in enumerate(m['rows']) if r[0]=='receipt']
        self.assertEqual(view(raw, m, [wrong])['mapping']['stage'], 'hold')
        v = view(raw, m, [right])
        self.assertEqual((int(v['total']), int(v['due'])), (819,660))
        self.assertEqual(v['trust']['dispute'], 'disputed')
        self.assertFalse(v['trust']['paymentAuthorized'])

    def test_tab_name_can_contradict_service_roles(self):
        from io import BytesIO
        from zipfile import ZipFile
        dest = BytesIO()
        with ZipFile(EXAMPLES / 'july.xlsx') as src, ZipFile(dest, 'w') as out:
            for name in src.namelist():
                data = src.read(name)
                if name == 'xl/workbook.xml':
                    data = data.replace(b'Activity', b'Payments')
                out.writestr(name, data)
        self.assertNotIn('mapOffer',view(dest.getvalue()))

    def test_no_partial_or_stale_confirmation(self):
        m = view(SIMPLE, view(SIMPLE)['mapOffer'])['mapping']
        self.assertEqual(view(SIMPLE, m, [1])['mapping']['stage'], 'hold')
        for move in ([False], [], [0,0], [2]):
            with self.assertRaises(ValueError):
                view(SIMPLE, m, move)
        with self.assertRaises(ValueError):
            view(SIMPLE+b'\n', m, [0])

    def test_signed_receipt_and_credit(self):
        for raw in (PAID, PAID.replace(b'-10', b'(10)')):
            v = teach(raw)
            self.assertEqual(int(v['due']),40)
            self.assertEqual(v['mapping']['taught'][-1]['role'], 'payment')
            self.assertFalse(v['trust']['paymentAuthorized'])
        for ref in (b'R-721-CHARGEDBACK', b'R-721-NSF', b'STOPPED-721', b'R-721-UNSUCCESSFUL'):
            self.blocked(PAID.replace(b'R-721',ref))
        self.blocked(PAID.replace(b'Receipt ID,R-721\n', b''))
        self.blocked(PAID.replace(b'Payment received', b'Payment'))
        self.blocked(PAID.replace(b'Amount due,40', b'Amount due,60'))
        self.assertEqual(int(teach((EXAMPLES / 'cloud.csv').read_bytes())['due']),670)

    def test_multiple_schedules_and_subtotals(self):
        raw = SIMPLE.replace(b'Storage', b'Section subtotal,40\nTask,Work value\nStorage')
        self.assertEqual(int(teach(raw)['due']),50)
        self.blocked(raw.replace(b'subtotal,40',b'subtotal,39'))
        self.blocked(raw.replace(b'Storage,10\n',b''))

    def test_transpose_complete_priced_schedule(self):
        raw = SIMPLE.replace(b'Task,Work value\nCompute,40\nStorage,10',
                             b'Task,Compute,Storage\nUnits,8,1\nUnit fee,5,10\nBillable value,40,10')
        self.assertEqual(int(teach(raw)['due']),50)
        self.blocked(raw.replace(b'fee,5', b'fee,6'))
        self.blocked(raw.replace(b'Units,8,1', b'Units,8'))

    def test_repeated_receipt_identifier(self):
        header = b'\nReceipt ID,Invoice number,Amount\n'
        raw = SIMPLE.replace(b'due,50',b'due,40')+header+b'R-11,RM-32,10'+header+b'R-11,RM-33,10'
        self.assertNotIn('mapOffer',view(raw))

    def test_flags_are_not_inferred_from_heading(self):
        for status,expected in [(b'No',False),(b'Not disputed',False),(b'Yes',True)]:
            v = teach(SIMPLE+b'\nDispute status,'+status)
            self.assertTrue(v['trust']['checkedBalance'])
            self.assertEqual(v['trust']['dispute']=='disputed',expected)

    def test_no_dismissal_of_warnings_or_unmapped_amounts(self):
        for text in (b'Court Ordered Stay',b'Double Billed',b'Open Protest',b'Unpaid',
                     b'Decimal Shift',b'Double Counted',b'Entry Repeated',b'Test Charge'):
            with self.subTest(text=text):
                self.blocked(text+b'\n'+SIMPLE)
                self.blocked(SIMPLE.replace(b'Storage',text))
        for extra in (b'Possible offset,5',b'Currency,GBP',b'Invoice number,RM-31',
                      b'Opening balance,Payments',b'Tax,5',b'Credit,10'):
            self.blocked(SIMPLE+b'\n'+extra)

    def test_closed_period_requires_zero_and_prior_date(self):
        raw = (b'Closed periods\n"Previous periods - closed, excluded from current bill"\n'
               b'Period,Amount,Outstanding\n2025 Q2,70,0\nInvoice date,2026-01-12\n'+SIMPLE)
        self.assertEqual(teach(raw)['mapping']['taught'][0]['role'],'history')
        self.assertEqual(int(teach(raw)['due']),50)
        overlap = raw.replace(b'Work value',b'Work value,Service date').replace(
            b'Compute,40', b'Compute,40,2025-04-01').replace(b'Storage,10', b'Storage,10,2025-04-03')
        self.blocked(overlap)
        self.blocked(raw.replace(b'70,0',b'70,5'))
        self.blocked(raw.replace(b'2025',b'2026'))

    def test_allocation_cannot_hide_a_qualification(self):
        for word in (b'Do Not Bill',b'Not billable',b'No charge',b'Paid',b'EUR'):
            raw = SIMPLE.replace(b'Work value',b'Work value,Team').replace(
                b'40',b'40,'+word).replace(b'10',b'10,'+word)
            self.blocked(raw)

    def test_inconsistent_dates_and_revoked_references(self):
        raw = SIMPLE.replace(b'Task,Work value',b'Billing period,2025-03\nTask,Work value,Service date').replace(
            b'40', b'40,2025-03-01').replace(b'10', b'10,2025-03-28')
        self.assertEqual(int(teach(raw)['due']),50)
        self.blocked(raw.replace(b'2025-03-28',b'2026-03-28'))
        register = SIMPLE.replace(b'due,50',b'due,40')+b'\nReceipt ID,Invoice number,Amount\nREVOKED-1,RM-32,10'
        self.assertNotIn('mapOffer',view(register))

    def test_non_service_sections_cannot_be_taught_as_charges(self):
        for section in (b'Credit items',b'Payments',b'Receipts',b'Tax details'):
            self.blocked(SIMPLE.replace(b'Task',section+b'\nTask'))

    def test_denials_apply_only_to_whole_notices(self):
        for text in (b'No items on this bill are disputed.', b'This invoice is not in dispute.',
                     b'No charges are contested.'):
            v = teach(SIMPLE+b'\n'+text)
            self.assertTrue(v['trust']['checkedBalance'])
            self.assertFalse(v['mapping']['disputed'])
        for text in (b'This bill is disputed.',b'No dispute. The customer contests this charge.'):
            v = teach(SIMPLE+b'\n'+text)
            self.assertTrue(v.get('mapping',v.get('inspectOffer',{}))['disputed'])
            self.assertFalse(v['trust']['paymentAuthorized'])

    def test_inclusive_service_period(self):
        raw = SIMPLE.replace(b'Task,Work value',b'Billing period,2025-03-02 to 2025-03-28\nTask,Work value,Service date').replace(
            b'40',b'40,2025-03-02').replace(b'10',b'10,2025-03-28')
        self.assertEqual(int(teach(raw)['due']),50)
        self.blocked(raw.replace(b'40,2025-03-02',b'40,2025-03-01'))
        self.blocked(raw.replace(b'to 2025-03-28',b'to 2025-02-28'))

    def test_section_name_must_immediately_precede_the_charge_table(self):
        raw = SIMPLE.replace(b'Task,Work value',b'Compute usage - North\nTask,Work value')
        self.assertEqual(int(teach(raw)['due']),50)
        for text in (b'Past services',b'Estimated usage',b'Credit activity',b'Compute usage\nUnknown'):
            self.blocked(raw.replace(b'Compute usage - North',text))

    def test_labeled_receipt_and_unit_pair(self):
        raw = SIMPLE.replace(b'Task,Work value\nCompute,40\nStorage,10',
                             b'Task,Nodes,Price per node,Work value\nCompute,2,20,40\nStorage,2,5,10\n')
        self.assertEqual(int(teach(raw)['due']),50)
        self.blocked(raw.replace(b'per node',b'per minute'))
        self.blocked(raw.replace(b'2,5,10',b'2,6,10'))
        raw = raw.replace(b'Amount due,50',b'Receipt RC-X375 for invoice RM-32,10\nAmount due,40')
        m = teach(raw)['mapping']
        i = next(i for i,row in enumerate(m['rows']) if row[0]=='receipt')
        self.assertEqual(int(view(raw,m,[i])['due']),40)
        for bad in (b'FAIL-X375',b'RC-1234FAIL',b'NSF-4567'):
            self.assertNotIn('mapOffer',view(raw.replace(b'RC-X375',bad)))
        wrong = raw.replace(b'for invoice RM-32',b'for invoice RM-23')
        self.assertEqual(view(wrong,teach(wrong)['mapping'],[i])['mapping']['stage'],'hold')

    def test_pricing_duration_is_one_relationship(self):
        raw = SIMPLE.replace(b'Task,Work value\nCompute,40\nStorage,10',
                             b'Task,Days,Daily rate,Work value\nCompute,2,20,40\nStorage,2,5,10\n')
        self.assertEqual(int(teach(raw)['due']),50)
        for bad in (b'Hourly rate',b'Weekly rate',b'Monthly rate'):
            self.blocked(raw.replace(b'Daily rate',bad))
        with_units = raw.replace(b'Work value',b'Work value,Unit').replace(
            b',40\n',b',40,days\n').replace(b',10\n',b',10,hours\n')
        self.blocked(with_units)
        for title in (b'Revoked service',b'Unrendered service',b'Suppressed service'):
            self.blocked(SIMPLE.replace(b'Task',title))

    def test_closed_notices_and_mixed_clauses(self):
        for text in (b'Dispute status: resolved', b'Previous dispute withdrawn',
                     b'The dispute over this statement was closed.', b'No outstanding disputes.'):
            raw = SIMPLE+b'\n'+text
            result=teach(raw)
            self.assertFalse(result['mapping']['disputed'])
            mixed=teach(raw+b' New dispute pending.')
            self.assertFalse(mixed['trust']['checkedBalance'])
            self.assertTrue(mixed.get('mapping',mixed.get('inspectOffer',{}))['disputed'])

    def test_unresolved_dispute_language_is_a_question(self):
        raw=SIMPLE+b'\nAsk accounting about the dispute process.'
        offer=view(raw)['inspectOffer']
        for denial in (b'There is no new dispute pending.',b'No new dispute open.'):
            self.assertFalse(view(SIMPLE+b'\n'+denial)['inspectOffer']['disputed'])
        self.assertTrue(offer['checkNotice'])
        self.assertFalse(offer['disputed'])
        m=view(raw,offer)['mapping']
        self.assertTrue(m['checkNotice'])
        self.assertFalse(m['disputed'])
        self.blocked(raw)

    def test_layout_is_a_hint_only(self):
        a,b = [teach((EXAMPLES/name).read_bytes())['mapping'] for name in ('bridge.csv','changed.csv')]
        self.assertEqual(a['shape'],b['shape'])
        self.assertEqual((a['stage'],b['stage']),('checked','hold'))
        self.assertIn('USD 20.00 lower',b['equation'])
        self.assertNotIn('USD',b['reason'])
        self.assertNotEqual(teach(SIMPLE)['mapping']['shape'],teach(SIMPLE.replace(b'USD',b'EUR'))['mapping']['shape'])
