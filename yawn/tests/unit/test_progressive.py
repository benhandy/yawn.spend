"""Progressive decisions through the same request boundary as Workspace."""
import unittest
from xml.sax.saxutils import escape

from test_table_review import view
from test_tables import workbook


BILL = b"""Invoice number,XY-68
Currency,USD

Harbor Branch
Service,Line amount
Compute,65

Hill Branch
Service,Line amount
Storage,35

Invoice total,100
Amount due,100
"""

RECEIPTS = BILL.replace(b'Amount due,100', b"""Amount due,70

Receipt ID,Invoice number,Payment applied
R-10,XY-69,30
R-11,XY-68,30""")

CREDIT = BILL.replace(b'Invoice total,100\nAmount due,100',
                      b'Account credit,5\nInvoice total,95\nAmount due,95')


def enter(raw):
    preview = view(raw)
    offer = preview['inspectOffer']
    assert offer['progressive']
    return view(raw, offer)


def choose(raw, current, option=0):
    model = current['mapping']
    return view(raw, model, [model['question']['id'], option])


def xml_rows(raw):
    rows = []
    for index, row in enumerate(raw.decode().splitlines(), 1):
        cells = [f'<c r="{chr(65+j)}{index}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
                 for j, value in enumerate(row.split(',')) if value]
        rows.append(f'<row r="{index}">' + ''.join(cells) + '</row>')
    return ''.join(rows)


def confirm(raw):
    current = enter(raw)
    for _ in range(12):
        if current['mapping']['stage'] != 'progress':
            return current
        current = choose(raw, current)
    raise AssertionError('Review failed to progress.')


class ProgressiveReview(unittest.TestCase):
    def test_independent_scope_and_columns_survive_revisions(self):
        result = enter(BILL)
        self.assertEqual(result['mapping']['question']['label'], 'Harbor Branch')
        self.assertFalse(result['trust']['checkedCharges'])
        self.assertNotIn('XY-68', str(view(BILL)['inspectOffer']))
        one = choose(BILL, result)
        self.assertEqual(one['mapping']['question']['role'], 'amount')
        two = choose(BILL, one)
        self.assertEqual(two['mapping']['question']['label'], 'Hill Branch')
        three = choose(BILL, two)
        four = choose(BILL, three)
        self.assertTrue(four['trust']['checkedBalance'])
        self.assertFalse(four['trust']['paymentAuthorized'])
        self.assertEqual(four['due'], '100')
        m = four['mapping']
        first, amount, other, other_amount = [x['id'] for x in m['taught']]
        edit = view(BILL, m, [-1, first])
        self.assertEqual(edit['mapping']['path'], m['path'])
        self.assertEqual(edit['mapping']['question']['id'], first)
        held = choose(BILL, edit, -1)
        hm = held['mapping']
        self.assertFalse(held['trust']['checkedBalance'])
        self.assertEqual(hm['stage'], 'hold')
        self.assertEqual([x['id'] for x in hm['taught']], [first, other, other_amount])
        redo = choose(BILL, view(BILL, hm, [-1, first]))
        self.assertEqual(redo['mapping']['question']['id'], amount)
        self.assertEqual(choose(BILL, redo)['due'], '100')

    def test_decline_then_continue_to_other_section_and_credit(self):
        result = choose(CREDIT, enter(CREDIT), -1)
        self.assertEqual(result['mapping']['question']['label'], 'Hill Branch')
        result = choose(CREDIT, choose(CREDIT, result))
        self.assertEqual(result['mapping']['question']['role'], 'credit')
        result = choose(CREDIT, result)
        self.assertEqual(result['mapping']['stage'], 'hold')
        self.assertFalse(result['trust']['checkedBalance'])
        self.assertEqual(confirm(CREDIT)['due'], '95')

    def test_receipts_require_exact_invoice_ref_even_when_amounts_match(self):
        result = confirm(RECEIPTS)
        m = result['mapping']
        self.assertEqual(m['stage'], 'receipt')
        roles = [i for i, row in enumerate(m['rows']) if row[0] == 'receipt']
        wrong = view(RECEIPTS, m, [roles[0]])
        self.assertFalse(wrong['trust']['checkedBalance'])
        self.assertTrue(wrong['mapping']['retryReceipt'])
        correct = view(RECEIPTS, m, [roles[1]])
        self.assertTrue(correct['trust']['checkedBalance'])
        self.assertEqual(correct['due'], '70')
        self.assertEqual(view(RECEIPTS, correct['mapping']), correct)
        edit = view(RECEIPTS, correct['mapping'], [-1, m['taught'][0]['id']])
        self.assertFalse(edit['trust']['checkedBalance'])
        self.assertEqual(edit['mapping']['question']['role'], 'section')
        self.assertTrue(view(RECEIPTS, edit['mapping'])['trust']['checkedBalance'])

    def test_unknown_rows_and_contradictory_totals_withhold_analysis(self):
        for raw in (
            BILL.replace(b'Hill Branch', b'Unallocated charge,5\n\nHill Branch'),
            BILL.replace(b'Invoice total,100', b'Invoice total,99'),
            BILL.replace(b'Amount due,100', b'Payment applied,30\nAmount due,70'),
            BILL.replace(b'Hill Branch', b'Received against invoice XY-96\n\nHill Branch'),
            BILL.replace(b'Compute,65', b'Compute,65\nStorage,35').replace(b'Storage,35\n\nInvoice', b'Compute,65\n\nInvoice'),
            BILL.replace(b'Harbor Branch', b'Draft estimate only\nHarbor Branch'),
        ):
            with self.subTest(raw=raw):
                result = confirm(raw)
                self.assertFalse(result['trust']['checkedBalance'])
                self.assertFalse(result['ready'])
                self.assertEqual(result['mapping']['stage'], 'hold')

    def test_conflicting_prices_and_disputes(self):
        for suffix in (b'\nUnresolved dispute may affect this invoice', b'\nInvoice XY-96 is disputed'):
            result = confirm(BILL + suffix)
            self.assertFalse(result['trust']['checkedBalance'])
            self.assertTrue(result['mapping']['disputed'] or result['mapping']['checkNotice'])
        disputed = confirm(BILL + b'\nInvoice disputed')
        self.assertTrue(disputed['trust']['checkedBalance'])
        self.assertTrue(disputed['mapping']['disputed'])
        self.assertFalse(disputed['trust']['paymentAuthorized'])
        raw = BILL.replace(b'Service,Line amount\nCompute,65', b'Service,Quantity,Unit price,Line amount\nCompute,4,10,65')
        # A complete four-role shape can enter review. Incompatible rates
        # must never be replaced by the printed amounts on that same bill.
        self.assertFalse(confirm(raw)['trust']['checkedBalance'])

    def test_adjacent_controls_cannot_borrow_a_priced_column(self):
        raw = (BILL.replace(b'Service,Line amount\nCompute,65',
                            b'Service,Quantity,Unit price,Line amount\nCompute,1,65,65')
               .replace(b'Service,Line amount\nStorage,35',
                        b'Service,Quantity,Unit price,Line amount\nStorage,1,35,35')
               .replace(b'\n\nInvoice total,100', b'\nInvoice total,,100'))
        result = confirm(raw)
        self.assertFalse(result['trust']['checkedBalance'])
        self.assertEqual(result['mapping']['stage'], 'hold')
        detached = raw.replace(b'\nInvoice total,,100', b'\n\nInvoice total,,100')
        self.assertEqual(confirm(detached)['due'], '100')

    def test_intervening_total_or_notice_cannot_clear_rate_column_scope(self):
        priced = (BILL.replace(b'Service,Line amount\nCompute,65',
                               b'Service,Quantity,Unit price,Line amount\nCompute,1,65,65')
                  .replace(b'Service,Line amount\nStorage,35',
                           b'Service,Quantity,Unit price,Line amount\nStorage,1,35,35'))
        for summary in (b'Invoice total,,,100\nAmount due,,100',
                        b'Invoice disputed\nInvoice total,,100\nAmount due,,,100',
                        b'Invoice total,,,95\nCredit,,5\nAmount due,,,95'):
            raw = priced.replace(b'\n\nInvoice total,100\nAmount due,100', b'\n' + summary)
            with self.subTest(summary=summary):
                result = confirm(raw)
                self.assertFalse(result['trust']['checkedBalance'])
                self.assertIn('quantity or unit price column', result['mapping']['reason'])
        detached = priced.replace(b'\n\nInvoice total,100\nAmount due,100',
                                  b'\nInvoice Summary\nInvoice total,,100\nAmount due,,100')
        self.assertEqual(confirm(detached)['due'], '100')

    def test_other_sheet_cannot_supply_unscoped_controls(self):
        main, controls = BILL.split(b'Invoice total')
        file = workbook(xml_rows(b'Invoice total'+controls), extra={
            'xl/worksheets/sheet2.xml': f'<worksheet><sheetData>{xml_rows(main)}</sheetData></worksheet>'
        })
        result = confirm(file)
        self.assertFalse(result['trust']['checkedBalance'])
        self.assertIn('invoice number and currency on this worksheet', result['mapping']['reason'])

    def test_historical_and_draft_descriptions_stay_on_hold(self):
        for label in (b'Previous Services', b'Historical Services', b'Draft Services', b'Closed Services',
                      b'Former Services', b'Last Month Services', b'Old Services', b'CAD Services',
                      b'In Cents Services', b'Amounts in Cents Section', b'Canadian Dollars Services'):
            with self.subTest(title=label):
                self.assertFalse(confirm(BILL.replace(b'Harbor Branch', label))['ready'])
        for label in (b'Historical compute', b'Compute from last billing period', b'Compute from preceding month',
                      b'Compute from last billing cycle', b'Compute from preceding invoice quarter',
                      b'Cumulative compute', b'Compute quarter-to-date', b'Compute carried forward'):
            with self.subTest(service=label):
                self.assertFalse(confirm(BILL.replace(b'Compute,65', label+b',65'))['ready'])

    def test_matching_units_cannot_turn_deposit_column_into_line_cost(self):
        raw = BILL.replace(b'Service,Line amount\nCompute,65', b'Service,Quantity,Unit price,Deposit\nCompute,1,65,65')
        raw = raw.replace(b'Invoice total,100', b'Service subtotal,100\nInvoice total,100')
        for header in (b'Deposit', b'Refundable', b'Unallocated', b'Paid by buyer', b'Unposted'):
            with self.subTest(header=header):
                self.assertFalse(confirm(raw.replace(b'Deposit', header))['ready'])

    def test_choices_are_bound_and_server_generated(self):
        current = enter(BILL)
        change = BILL.replace(b'Compute,65', b'Compute,64')
        with self.assertRaises(ValueError):
            choose(change, current)
        mapping = current['mapping']
        index = mapping['question']['id']
        for move in ([index, 2], [index+1, 0], [index, True], [-1, index], [index, -2], [0, 1], [index, 0, 0]):
            with self.subTest(move=move), self.assertRaises(ValueError):
                view(BILL, mapping, move)
