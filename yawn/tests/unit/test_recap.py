"""Service charges and settlement controls occupy distinct source cells."""
import json
from unittest import TestCase

from evidence import recap, tables
from evidence.ordinary import review


HEADER = (b'Invoice number,Customer,Currency,Description,Line amount,Charges subtotal,'
          b'Tax,Credits applied,Payment received,Amount due,Dispute status\n')
FIRST = b'IV7,Lake,USD,Storage,8,12,3,2,5,8,Undisputed\n'
LAST = b'IV7,Lake,USD,Hosting,4,12,3,2,5,8,Undisputed'
COVER = b'Supplier,Harbor\nBill to,Lake\nInvoice number,IV7\nCurrency,USD\n'
ITEMS = b'\nLine ID,Service,Amount\na,Storage,8\nb,Hosting,4\n'
FOOT = b'\nCharges subtotal,12\nTax,3\nCredits applied,2\nPayment received,5\nAmount due,8'


class Recap(TestCase):
    def verified(self, raw):
        result = review([raw])[0]
        self.assertTrue(result['trust']['checkedBalance'], result)
        self.assertEqual((result['total'], result['due']), ('12', '8'))
        self.assertEqual(result['normalized']['payment'], '5')
        self.assertNotIn('Lake', str(result))
        return result

    def held(self, raw):
        result = review([raw])[0]
        self.assertFalse(result['trust']['checkedBalance'], result)
        self.assertNotIn('due', result)

    def test_repetition_and_sparse_columns(self):
        repeated = self.verified(HEADER + FIRST + LAST)
        self.assertEqual(repeated['evidence']['witnesses']['invoice_payment'], 2)
        self.assertEqual(repeated['trust']['dispute'], 'undisputed')
        sparse = HEADER + FIRST + b'IV7,Lake,USD,Hosting,4,,,,,,'
        self.verified(sparse)
        for before, after in [(b'IV7', b'IV8'), (b'Lake', b'Brook'), (b'USD', b'EUR'),
                              (b',12,', b',13,'), (b',3,', b',4,'), (b',5,', b',6,'),
                              (b'Undisputed', b'Disputed'), (b'IV7', b'')]:
            self.held(HEADER + FIRST + LAST.replace(before, after))
        self.held(sparse.replace(b',5,', b',,'))
        self.held(sparse.replace(b'Payment received', b'Payment pending'))

    def test_one_schedule_and_footer(self):
        raw = COVER + ITEMS + FOOT
        self.verified(raw)
        ledger = recap.read(raw, tables.read(raw))
        self.assertEqual(ledger.lines[1]['amount'].source, 'Sheet 1 · row 8 · column C')
        self.assertEqual(ledger.controls['tax'][0].source, 'Sheet 1 · row 11 · column B')
        for bad in (raw + b'\nPayment received,5', raw + b'\nOther credit,2',
                    raw.replace(b'Hosting', b'Tax'), raw.replace(b'b,Hosting', b'A,Hosting'),
                    raw.replace(b'12', b'13').replace(b'Amount due,8', b'Amount due,9'),
                    raw.replace(b'IV7', b'unknown'), raw.replace(b',4', b',4,9'),
                    raw.replace(b'applied,2', b'applied,-2'), raw.replace(b'due,8', b'due,9')):
            self.held(bad)

    def test_horizontal_and_generic_records(self):
        raw = (b'Invoice number,Currency,Bill to\nIV7,USD,Lake\n' + ITEMS +
               b'Charges subtotal,Tax,Credits applied,Payment received,Amount due\n12,3,2,5,8')
        self.verified(raw)
        rows = [dict((f'column{i}', v) for i, v in enumerate(line.split(','), 1))
                for line in raw.decode().splitlines() if line]
        self.verified(json.dumps(rows).encode())
        rows[0]['comment'] = 'Older revision'
        self.held(json.dumps(rows).encode())

    def test_nested_typed_parent(self):
        parent = dict(invoice_number='IV7', currency='USD',
                      summary=dict(charges_subtotal=12, tax=3, credits_applied=2,
                                   payment_received=5, amount_due=8),
                      items=[dict(service='Hosting', amount=4.25), dict(amount=7.75, service='Storage')])
        raw = json.dumps(parent).encode()
        self.verified(raw)
        ledger = recap.read(raw, None)
        self.assertIsInstance(ledger.lines[0]['amount'].text, tables.Numeric)
        self.assertEqual(ledger.lines[1]['amount'].source, 'Record 1 · field 4 · entry 2 · field 1')
        for change in (dict(items=parent['items'] + [dict(service='Missing', amount=1)]),
                       dict(extra=[dict(amount=5)]), dict(other=dict(payment=1)),
                       dict(items=[dict(service='Hosting', amount=12, invoice_number='IV8')])):
            self.held(json.dumps({**parent, **change}).encode())

    def test_no_inferred_payment_or_final_total(self):
        raw = COVER + ITEMS + FOOT.replace(b'Payment received,5\n', b'')
        self.held(raw)
        ledger = recap.read(raw, tables.read(raw))
        self.assertNotIn('invoice_payment', ledger.controls)
        no_due = raw.split(b'\nAmount due')[0]
        self.assertNotIn('payable', recap.read(no_due, tables.read(no_due)).controls)
        for other in (raw + b'\nInvoice total,13', raw.replace(b'Charges subtotal', b'Subtotal')):
            self.assertIsNone(recap.read(other, tables.read(other)))

    def test_section_label_requires_immediate_item_header(self):
        for label in (b'Service detail\n', b'Service details\n'):
            self.verified(COVER + label + ITEMS + FOOT)
            self.held(COVER + ITEMS + FOOT + b'\n' + label)
            self.held(label + COVER + ITEMS + FOOT)
            self.held(COVER + label + label + ITEMS + FOOT)
        self.held(COVER + b'Unassigned service detail\n' + ITEMS + FOOT)

    def test_parallel_arrays_preserve_positions(self):
        record = dict(invoice_number='IV7', currency='USD',
                      settlement=dict(charges_subtotal=12, tax=3, credits_applied=2,
                                      payment_received=5, amount_due=8),
                      amount=[4.25, 7.75], service=['Hosting', 'Storage'])
        raw = json.dumps(record).encode()
        self.verified(raw)
        ledger = recap.read(raw, None)
        self.assertIsInstance(ledger.lines[0]['amount'].text, tables.Numeric)
        self.assertEqual(ledger.lines[1]['amount'].source, 'Record 1 · field 4 · entry 2')
        self.assertEqual(ledger.lines[1]['service'].source, 'Record 1 · field 5 · entry 2')
        for change in (dict(amount=[12]), dict(service=['Storage']), dict(amount=[12, None]),
                       dict(amount=[12, 0], service=['Hosting', '']), dict(amount=[4, 9]),
                       dict(line_id=['A', 'B']), dict(items=[dict(service='Hosting', amount=12)]),
                       dict(amount=[4, '=8']), dict(service=['Tax', 'Storage'])):
            self.held(json.dumps({**record, **change}).encode())

    def test_subtotal_does_not_authorize_a_balance_or_comparison(self):
        raw = COVER + ITEMS + b'Charges subtotal,12'
        view, follow = review([raw])
        self.assertIsNone(follow)
        self.assertTrue(view['trust']['checkedCharges'])
        self.assertFalse(view['trust']['checkedBalance'])
        self.assertNotIn('due',view)
        self.assertEqual(view['trust']['state'],'partial')
        self.assertNotIn('invoice',[f['role'] for f in view['evidence']['facts']])

    def test_invoice_warning_does_not_claim_an_item_is_disputed(self):
        view = review([COVER + b'Dispute status,Disputed\n' + ITEMS + FOOT])[0]
        self.assertEqual(view['trust']['dispute'],'disputed')
        self.assertTrue(view['trust']['checkedBalance'])
        self.assertNotIn('disputed item',str(view).lower())
