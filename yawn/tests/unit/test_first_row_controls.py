"""An invoice assertion may appear once beside fully identified items."""
import json
from unittest import TestCase

from benchmark.workbook import workbook
from evidence.ordinary import review


HEADER = ['Invoice', 'Line ID', 'Currency', 'Service', 'Amount', 'Invoice total', 'Due']
ROWS = [
    ['IV-73', 'A', 'USD', 'Compute', '8', '15', '15'],
    ['IV-73', 'B', 'USD', 'Storage', '4', '', ''],
    ['IV-73', 'C', 'USD', 'Hosting', '3', '', ''],
]


def preview(rows, header=HEADER):
    raw = '\n'.join(','.join(row) for row in [header, *rows]).encode()
    return review([raw])[0]


class FirstRowControls(TestCase):
    def test_one_witness_across_representations(self):
        records = [{k: v for k, v in zip(HEADER, row) if v} for row in ROWS]
        for view in (preview(ROWS), review([json.dumps(records).encode()])[0],
                     review([workbook({'Items': [HEADER, *ROWS]})])[0]):
            self.assertEqual(view['trust']['state'], 'verified', view)
            self.assertEqual(view['due'], '15')
            self.assertEqual(view['normalized'], dict(controls=1, charges=3))
            self.assertEqual(view['evidence']['witnesses'], dict(billed=1, payable=1))
            self.assertEqual(view['evidence']['confirmations'], [])
            self.assertNotIn('IV-73', str(view))
        facts = {f['role']: f['source'] for f in preview(ROWS)['evidence']['facts']}
        self.assertEqual(facts['invoice'], 'Sheet 1 · row 2 · column F')
        self.assertEqual(facts['balance'], 'Sheet 1 · row 2 · column G')

    def test_opening_and_payment_must_be_complete_and_reconcile(self):
        header = HEADER + ['Opening balance', 'Amount paid']
        rows = [ROWS[0][:-1] + ['17', '7', '5'], *[r + ['', ''] for r in ROWS[1:]]]
        view = preview(rows, header)
        self.assertEqual(view['due'], '17', view)
        self.assertEqual(view['normalized']['payment'], '5')
        self.assertEqual(view['evidence']['witnesses'], dict(billed=1, payable=1, prior=1, paid=1))
        for pair in (['', '5'], ['7', ''], ['8', '5'], ['7', '4']):
            self.held([rows[0][:-2] + pair, *rows[1:]], header)
        self.held([r[:-1] for r in rows], header[:-1])
        self.held([r[:-2] + [r[-1]] for r in rows], header[:-2] + ['Amount paid'])

    def held(self, rows, header=HEADER):
        view = preview(rows, header)
        self.assertFalse(view['ready'], view)
        self.assertNotIn('due', view)
        self.assertNotIn('question', view['items'][0])

    def test_all_or_none_and_no_mixed_layouts(self):
        first, second, last = ROWS
        for pair in (['15', ''], ['', '15'], ['15', '15'], ['15', '14'], ['0', '0']):
            self.held([first, second, last[:-2] + pair])
            self.held([first, second[:-2] + pair, last])
        for pair in (['15', ''], ['', '15'], ['14', '14'], ['15', '14']):
            self.held([first[:-2] + pair, second, last])
        self.held([second, first, last])
        self.held(ROWS + [['IV-74', *r[1:]] for r in ROWS])

    def test_require_every_item_and_scope_field(self):
        for j, value in enumerate(['IV-94', 'a', 'CAD', 'Storage excluded', '3']):
            for bad in ('', value):
                rows = [r.copy() for r in ROWS]
                rows[1][j] = bad
                self.held(rows)
        self.held([[r[0], *r[2:]] for r in ROWS], [HEADER[0], *HEADER[2:]])
        for account in ('', 'Other'):
            self.held([r + [account if i == 1 else 'West'] for i, r in enumerate(ROWS)],
                      HEADER + ['Account'])

    def test_decimal_example_uses_money_not_quantity(self):
        header = HEADER[:4] + ['Quantity', 'Unit Price'] + HEADER[4:]
        row = ROWS[0][:4] + ['1.200', '4', '4.800', '4.800', '4.800']
        question = preview([row], header)['items'][0]['question']
        self.assertEqual(question['references'][0]['source'], 'Sheet 1 · row 2 · column G')
        self.assertEqual(question['options'][0]['example'], '4.800 means USD 4.80')

    def test_account_close_requires_history_even_if_amounts_match(self):
        self.held(ROWS, HEADER[:-1] + ['Closing balance'])
        self.held([r + ['AC13'] for r in ROWS], HEADER[:-1] + ['Closing balance', 'Account'])
        header = HEADER[:-1] + ['Closing balance', 'Provider', 'Amount paid']
        self.held([r[:5] + ['15', '12', provider, paid] for r, provider, paid in
                   zip(ROWS, ['One', 'Two', 'One'], ['', '3', ''])], header)

    def test_zero_based_item_numbers_are_not_invoice_references(self):
        rows = [[r[0], str(i), *r[2:]] for i, r in enumerate(ROWS)]
        self.assertEqual(preview(rows)['due'], '15')
        self.held([rows[0], [rows[1][0], '0', *rows[1][2:]], rows[2]])
        self.held([['0', *r[1:]] for r in rows])
        self.held([[r[0], '000' if i == 0 else r[1], *r[2:]] for i,r in enumerate(rows)])
