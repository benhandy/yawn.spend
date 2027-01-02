"""Counterexamples for scoped signed registers and matched price dimensions."""
import json
import unittest

from evidence import ordinary, regions, structured_bill, tables


REGISTER = b"""Currency,Invoice number,Product,Charge
EUR,A-5,Search,12.35
EUR,A-5,Sales tax,1.23
EUR,A-5,Service credit,-2.00
EUR,A-5,Total,11.58
EUR,A-5,Payment received,-4.00
EUR,A-5,Balance due,7.58
"""
BILL = dict(invoice_id='A-5', currency='EUR',
            services=[dict(sku_name='Search', billed_amount='12.35'),
                      dict(sku_name='Sales tax', billed_amount='1.23'),
                      dict(sku_name='Service credit', billed_amount='-2.00')],
            total_charges='11.58', payment_received='-4.00', amount_due='7.58')


def read(data):
    raw = data if isinstance(data, bytes) else json.dumps(data).encode()
    return ordinary.review([raw])[0]


class SemanticContextTest(unittest.TestCase):
    def held(self, data):
        view = read(data)
        self.assertFalse(view['ready'], view)
        self.assertNotIn('due', view)

    def test_recognition_precedes_accounting(self):
        # The parser preserves roles and evidence even if the math is wrong.
        for doc in (regions.extract(tables.read(REGISTER.replace(b'11.58', b'11.59'))),
                    structured_bill.extract(json.dumps(dict(BILL, total_charges='11.59')).encode())):
            self.assertEqual([r['kind'][0] for r in doc.lines], ['charge', 'tax', 'credit'])
            self.assertEqual({k: v for k, v, _ in doc.fields}['invoice_payment'], '4.00')
            self.assertTrue(all(loc for _, _, loc in doc.fields))
        self.held(REGISTER.replace(b'11.58', b'11.59'))
        self.held(dict(BILL, total_charges='11.59'))

    def test_formats_and_exact_locale(self):
        for raw in (REGISTER, REGISTER.replace(b',', b'\t').replace(b'.', b','),
                    BILL, {'invoice': BILL}, b'\n'.join(
                        json.dumps(dict(zip(('Currency', 'Invoice', 'Service', 'Amount'),
                                            line.split(',')))).encode()
                        for line in REGISTER.decode().splitlines()[1:])):
            view = read(raw)
            self.assertTrue(view.get('reconciled'), view)
            self.assertEqual((view['total'], view['due'], view['currency']), ('11.58', '7.58', 'EUR'))
            self.assertNotIn('A-5', str(view))

    def test_no_implied_scope_or_unsigned_movements(self):
        for before, after in ((b'A-5,Payment', b'A-6,Payment'), (b'Payment received', b'Paid to date'),
                              (b'Payment received', b'Account payment'), (b'Balance due', b'Closing balance'),
                              (b'-4.00', b'4.00'), (b'Search', b'Draft charge'), (b'Search', b'Unit price'),
                              (b'Search', b'Excluded'), (b'Search', b'Fee USD'),
                              (b'Sales tax', b'Tax included'), (b'Service credit', b'Account credit'),
                              (b'Service credit', b'Subscription'), (b'EUR,A-5,Total', b'USD,A-5,Total')):
            with self.subTest(after=after):
                self.held(REGISTER.replace(before, after))
        self.held(REGISTER + b'EUR,A-5,Storage,0\n')
        self.held(dict(BILL, transaction_id='A-5', invoice_id=None))
        self.held(dict(BILL, tax='1.23'))
        self.held(dict(BILL, services=[dict(BILL['services'][0], amount='12.35'), *BILL['services'][1:]]))

    def test_inline_qualifiers_override_balanced_amounts(self):
        for qualifier in ('no charge', 'usd', 'in thousands', 'per 1000 requests', 'paid',
                          'written off', 'not due', 'invoice #A-13', 'free', 'per seat',
                          'no cost', 'non-chargeable', 'do not pay', 'in 1000s', 'in cents', 'in micros', 'in cent', 'prior month', 'pending', 'in JpY', 'under review - excluded'):
            with self.subTest(qualifier=qualifier):
                label = 'Seat ' + qualifier
                self.held(REGISTER.replace(b'Search', label.encode()))
                self.held(dict(BILL, services=[dict(BILL['services'][0], sku_name=label), *BILL['services'][1:]]))

    def test_dispute_requires_evidence_of_inclusion(self):
        def annotated(status):
            return dict(BILL, services=[dict(BILL['services'][0], status=status), *BILL['services'][1:]])
        view = read(annotated('Disputed (included in total)'))
        self.assertTrue(view['contested'])
        self.assertEqual(view['due'], '7.58')
        for status in ('Disputed', 'Excluded', 'Pending'):
            self.held(annotated(status))

    def test_partial_status_is_not_undisputed(self):
        def status(statuses):
            data = dict(BILL, services=[dict(row, status=s) for row, s in zip(BILL['services'], statuses)])
            return structured_bill.extract(json.dumps(data).encode())
        self.assertTrue(status(['Undisputed'] * 3).status_column)
        self.assertFalse(status(['Undisputed'] * 3).blank_status)
        self.assertTrue(status(['Undisputed', None, '']).blank_status)
        self.assertFalse(structured_bill.extract(json.dumps(BILL).encode()).status_column)

    def test_ambiguity_and_typed_decimals(self):
        raw = b'{"invoice":"31","currency":"GBP","items":[{"item":"Compute","cost":"7.000"}],"total":"7.000","amount_due":"7.000"}'
        self.assertEqual(read(raw)['items'][0]['question']['key'], 'numbers')
        self.assertEqual(read(raw.replace(b'"7.000"', b'7.000'))['due'], '7')
        self.assertEqual(read(raw.replace(b'"7.000"', b'0'))['due'], '0')
        self.held(raw.replace(b'"7.000"', b'null', 1))

    def test_product_names_as_mixed_posting_labels(self):
        raw = (b'Currency,Product name,Billed amount\nGBP,Storage,8\nGBP,Service credit,-1\n'
               b'GBP,Total charges,7\nGBP,Payment received,-2\nGBP,Amount due,5\n')
        for heading in (b'SKU name', b'Product name', b'Service name'):
            body = raw.replace(b'Product name', heading)
            view = read(body)
            self.assertEqual((view['total'], view['due']), ('7', '5'))
            self.held(body.replace(b'Storage,8', b'Storage,4\nGBP,STORAGE,4'))
            for other in (b'Unapplied cash', b'Chargeback', b'Carried debt', b'Cash applied'):
                self.held(body.replace(b'Storage', other))
            self.held(body.replace(b'Storage', b'Storage written off'))
            self.held(body.replace(b'Storage', b'Storage eur'))
            self.held(body.replace(b'Service credit', b'Subscription'))
            self.held(body.replace(b'GBP,Total charges,7\n', b''))
            self.held(body.replace(b'GBP,Payment', b'EUR,Payment'))
            self.held(body.replace(b'charges,7', b'charges,6'))
            self.held(body.replace(b'Payment received', b'Payment on prior balance'))

    def test_unit_price_needs_the_right_quantity(self):
        raw = (b'Invoice number,B83\nCurrency,GBP\nDescription,Tokens,Price per million tokens,Amount\n'
               b'Search,250000,4,1\nSubtotal,1\nAmount due,1\n')
        self.assertEqual(read(raw)['due'], '1')
        self.assertEqual(read(raw.replace(b'Tokens,Price per million tokens', b'Requests,Cost per request')
                             .replace(b'250000,4', b'4,0.25'))['due'], '1')
        for text in (b'Compute no charge', b'Compute EUR', b'Compute in cents',
                     b'Compute (excluded)', b'Compute per request', b'Compute per thousand tokens'):
            self.held(raw.replace(b'Search', text))
        self.held(raw.replace(b'250000,4', b'0.5,2000000'))
        self.held(raw.replace(b'250000,4', b'-250000,-4'))
        self.held(raw.replace(b'Tokens', b'Requests'))
        self.held(raw.replace(b'million', b'thousand'))
        self.held(raw.replace(b'250000,4', b'250000,4.000000000001'))
        self.held(raw.replace(b',Amount', b',Price basis,Amount').replace(b',4,1', b',4,1000000,1'))
