"""Public intake and structural invariants for hierarchical and event invoices."""
import json
from unittest import TestCase
from unittest.mock import patch

from evidence import streams, tables
from evidence.ordinary import review

OWNER = dict(invoice_id='Private-8', currency='EUR')
COVER = dict(OWNER, invoice_total='13', amount_due='8')
ITEM = dict(description='Storage', line_id='L1', line_amount='12')
POSTINGS = [('Charge','Storage','12'), ('Tax','VAT','2'), ('Credit','Service credit','1'),
            ('Payment','Receipt','5'), ('Invoice total','Issued','13'), ('Balance due','Remaining','8')]


def encode(value):
    return json.dumps(value).encode()


def preview(obj, **choices):
    raw = obj if isinstance(obj, bytes) else encode(obj)
    return review([raw], {'0':choices})[0]


def events():
    return [dict(OWNER, type=t, description=d, amount=a, event_id=i)
            for i,(t,d,a) in enumerate(POSTINGS, 1)]


def register():
    return ('Invoice ID,Currency,Type,Amount,Description,Receipt ID\n' +
            ''.join(f'Private-8,EUR,{t},{a},{d},' + ('R1' if t=='Payment' else '') + '\n'
                    for t,d,a in POSTINGS)).encode()


class Streams(TestCase):
    def checked(self, value):
        result = preview(value)
        self.assertEqual(result['trust']['state'], 'verified', result)
        self.assertEqual((result['total'], result['due']), ('13','8'))
        self.assertNotIn('Private', str(result))
        return result

    def held(self, value):
        result = preview(value)
        self.assertFalse(result['ready'], result)
        self.assertFalse(result['trust']['checkedBalance'])
        self.assertNotIn('due', result)
        self.assertNotIn('Private', str(result))

    def test_invariant_across_sections_and_event_order(self):
        adjustments = [dict(type=t, amount=a) for t,d,a in POSTINGS[1:4]]
        for raw in (dict(COVER, line_items=[ITEM], bill_to='Private Company', credit_amount=1,
                         payment_amount=5, tax_amount=2),
                    dict(invoice=COVER, services=[ITEM], adjustments=adjustments),
                    dict(invoice=dict(metadata=OWNER, usage_schedule=[ITEM], adjustments=adjustments,
                                      summary=dict(invoice_total=13, amount_due=8))),
                    events(), b'\n\n'.join(map(encode,reversed(events()))), register(),
                    register().replace(b',', b'\t')):
            with self.subTest(raw=raw):
                self.assertEqual(self.checked(raw)['normalized'],
                                 dict(charges=1, controls=1, payment='5', credit='1', tax='2'))

    def test_header_and_item_peers_need_explicit_ownership(self):
        summary = dict(COVER, payment_amount=5)
        line = dict(OWNER, description='Storage', line_amount=13)
        self.checked([summary,line])
        raw = b'\n\n'.join(map(encode,[summary,line]))
        self.checked(raw)
        self.assertIn('Record 3', streams.read(raw).lines[0]['amount'].source)
        for wrong in (dict(invoice_id='A'), dict(currency='CAD'), dict(invoice_number='Private-8'),
                      dict(hidden_fee=3),dict(account_id='B'), dict(disputed=None)):
            self.held([summary, line | wrong])
        self.held([summary,ITEM | dict(line_amount=13)])

    def test_conflicting_scope_and_competing_schedules(self):
        bill = dict(COVER, items=[ITEM], tax_amount=1, payment_amount=5, account_id='B')
        self.checked(bill)
        for extra in (dict(services=[ITEM]),dict(surcharge=0),dict(old_revision=[ITEM]),
                      dict(items=[ITEM,ITEM]),dict(account_number='B'),dict(payments=[dict(amount=2)]),
                      dict(summary=dict(invoice_total=12)),dict(summary=dict(currency='GBP'))):
            self.held(bill | extra)
        for wrong in (dict(account_id='C'),dict(invoice_id='Other'),dict(currency='USD'),
                      dict(invoice_number='Private-8'),dict(included_in_invoice=False),
                      dict(type='payment'),dict(description='Storage waived'),dict(line_amount='13')):
            self.held(dict(bill,items=[ITEM | wrong]))

    def test_typed_records_never_drop_non_charges(self):
        rows = events()
        for i, change in ((0,dict(event_id=3)), (0,dict(type='Refund')), (0,dict(receipt_id='R1')),
                          (1,dict(description='Tax included')), (2,dict(amount=-1)),
                          (3,dict(description='Unapplied')), (3,dict(currency='USD')),
                          (3,dict(invoice_id='other')), (4,dict(amount=12)), (5,dict(amount=7))):
            broken = rows.copy()
            broken[i] = broken[i] | change
            self.held(broken)
        self.held(rows + [rows[3]])
        self.held(rows + [dict(rows[3],event_id=22)])
        self.held(register().replace(b'Receipt,R1', b'Receipt,R1\nPrivate-8,EUR,Payment,5,Receipt,R1'))
        self.held(register().replace(b'Storage,', b'Storage,R2'))
        self.held(register().replace(b'Payment,5', b'Payment,-5'))

    def test_receipts_need_distinct_references_and_matching_totals(self):
        receipts = [dict(payment_id='P1', amount=2),dict(payment_id='P2', amount=3)]
        bill = dict(COVER, items=[ITEM], tax_amount=1, payments=receipts)
        self.checked(bill)
        self.checked(dict(bill,payment_amount=5))
        self.held(dict(bill,payment_amount=6))
        for bad in (dict(payment_id='p1'),dict(invoice_id='other'),dict(amount=-3),dict(amount=4)):
            self.held(dict(bill,payments=[receipts[0],receipts[1] | bad]))

    def test_disputes_are_linked_to_one_line(self):
        note = dict(line_id='L1', disputed=True, included_in_invoice=True)
        bill = dict(COVER, items=[ITEM], tax_amount=1, payment_amount=5, disputes=[note])
        self.assertEqual(self.checked(bill)['trust']['dispute'], 'disputed')
        for bad in (dict(line_id='other'),dict(included_in_invoice=False),dict(invoice_id='other')):
            self.held(dict(bill,disputes=[note | bad]))
        self.held(dict(bill,disputes=[note,note]))

    def test_arrays_are_selected_individually(self):
        a = dict(COVER, items=[ITEM], tax_amount=1, payment_amount=5)
        b = dict(a, invoice_id='Private-9', payment_amount=4, amount_due=9)
        for root in ([a,b],dict(invoices=[a,b])):
            question = preview(root)['items'][0]['question']
            self.assertEqual(question['key'],'invoice')
            self.assertEqual({preview(root,invoice=o['value'])['due'] for o in question['options']},
                             {'8','9'})
        self.held([a,a])
        self.held(dict(invoices=[a,b],payments=[dict(amount=5)]))
        self.held([a,dict(b,amount_due=8)])

    def test_repeated_controls_and_header_item_stream(self):
        records = [dict(OWNER,record_type='header'),
                   dict(OWNER,record_type='line',description='Hosting',amount=13),
                   dict(COVER,record_type='summary',payment_amount=5)]
        repeated = dict(COVER,record_type='summary',payment_amount='5.00',invoice_total='13.00')
        result = self.checked(records + [repeated])
        self.assertEqual(result['normalized']['controls'], 1)
        for change in (dict(payment_amount=4), dict(invoice_total='13.01'), dict(amount_due=9)):
            self.held(records + [repeated | change])

    def test_nested_location_accounts_for_preceding_arrays(self):
        raw = encode(dict(items=[ITEM], invoice_total=13, metadata=OWNER, tax_amount=1,
                          amount_due=8, payment_amount=5))
        ledger = streams.read(raw)
        self.assertEqual(ledger.controls['billed'][0].source, 'Record 1 · field 2')
        self.assertEqual(ledger.lines[0]['amount'].source, 'Record 1 · field 1 · entry 1 · field 3')
        self.assertEqual(ledger.scope['invoice'].source, 'Record 1 · field 3 · field 1')

    def test_wrong_record_role_missing_key_and_competing_periods(self):
        bill = dict(COVER, items=[ITEM], tax_amount=1, payment_amount=5, billing_period='2026-03')
        self.checked(dict(bill,items=[dict(ITEM,service_period='2026-02')]))
        self.held(dict(bill,items=[dict(ITEM,billing_period='2026-02')]))
        self.held(dict(bill,items=[dict(ITEM,billing_period_start='2026-03-01',service_end='2026-03-31')]))
        self.held(dict(bill,items=[dict(ITEM,type='header')]))
        self.held(dict(COVER, summary=dict(items=[ITEM]), tax_amount=1, payment_amount=5))
        self.held(register().replace(b'Receipt,R1', b'Receipt,'))
        a = dict(COVER, items=[ITEM], tax_amount=1,
                 payments=[dict(receipt_id='R9', payment_amount=5)])
        self.checked(a)
        self.held([a,dict(a,invoice_id='Private-9')])

    def test_bounds_and_legacy_dispatch(self):
        flat = [dict(COVER, **ITEM)]
        self.assertIsNone(streams.read(encode(flat)))
        raw = encode(dict(COVER, items=[ITEM]))
        with patch.object(tables, 'MAX_CELLS', 5), self.assertRaises(tables.Invalid):
            streams.read(raw)
        with self.assertRaises(TimeoutError), tables.limited(-1):
            streams.read(raw)
        for bad in (raw.replace(b'"Storage"', b'"@Private"'),
                    raw.replace(b'12"', b'12", "line_amount":"12"'), b'['*10 + raw + b']'*10):
            with self.assertRaises(tables.Invalid):
                streams.read(bad)

    def test_no_global_reuse_of_an_event_as_a_payment(self):
        for field in ('event_id','transaction_id','receipt_id'):
            bills = [dict(invoice_id=i,currency='USD',invoice_total=100,
                          items=[dict(service='Compute',amount=100)],due=80,
                          payments=[{field:'A', 'amount':20}]) for i in ('I','B')]
            self.held(bills)
            if field != 'receipt_id':
                for bill in bills:
                    bill['payments'][0]['receipt_id'] = bill['invoice_id']
                self.held(bills)

    def test_derived_discount_does_not_claim_to_be_printed(self):
        v = preview(b'Invoice,Currency,Invoice total,Due,Line ID,Charge amount,Discount amount\n'
                    b'A,USD,87,87,AA,70,12\nA,USD,87,87,AB,35,6')
        discount = next(f for f in v['evidence']['facts'] if f['role']=='discount')
        self.assertEqual((discount['status'], discount['amount']), ('calculated','18'))
        self.assertIn('sum',discount['basis'])
