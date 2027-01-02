from itertools import permutations
from unittest import TestCase

from evidence.meanings import category, roles


class FieldMeanings(TestCase):
    def test_header_context_is_independent_of_position(self):
        expected = {'Invoice #': 'invoice', 'Service': 'service', 'Amount': 'amount',
                    'invoice_total': 'total', 'Balance-due': 'due'}
        for header in permutations(expected):
            self.assertEqual(roles(header), tuple(expected[k] for k in header))
        self.assertEqual(roles(('Invoice', 'Currency', 'Amount', 'Total')),
                         ('invoice', 'currency', '', ''))
        self.assertEqual(roles(('Product', 'Amount', 'Line total', 'Total')),
                         ('service', 'amount', 'amount', ''))

    def test_different_identifiers_and_dimensions_stay_separate(self):
        self.assertEqual(roles(('Invoice number', 'Account ID', 'Issuer', 'Invoice revision',
                                'Transaction ID', 'Department', 'Team', 'Project code',
                                'Purchase order', 'Payment ID', 'Original invoice')),
                         ('invoice', 'account', 'issuer', 'revision', 'line_id',
                          'department', 'team', 'project', '', '', ''))

    def test_repeated_controls_require_scope(self):
        self.assertEqual(roles(('Item description', 'Amount', 'Invoice tax', 'Invoice credit',
                                'Invoice discount', 'Previous balance', 'Amount paid', 'Amount due')),
                         ('service', 'amount', 'tax', 'credit', 'discount', 'opening', 'paid', 'due'))
        self.assertEqual(roles(('Type', 'Disputed', 'Dispute status', 'Status', 'Invoice status')),
                         ('kind', 'disputed', 'status', '', ''))
        for heading in ('Credit', 'Credits', 'Credits used', 'Tax', 'Discount', 'Total',
                        'Subtotal', 'Due date', 'Payment', 'Estimated cost', 'Amount (%)',
                        'Charge USD', 'Amount (cents)', 'Invoice total + tax', 'Line total €',
                        'Amuont', 'Tax rate', 'Line tax', 'Period end exclusive'):
            with self.subTest(heading=heading):
                self.assertEqual(roles(('Service', heading)), ('service', ''))

    def test_meter_and_price_basis_survive_classification(self):
        for qty, rate in [('Tokens', 'Price per million tokens'),
                          ('Input tokens', 'Rate / 1M tokens'),
                          ('Qty (tokens)', 'Cost per 1 million tokens'),
                          ('Cached input tokens', 'Cost per 1,000,000 tokens'),
                          ('Reasoning tokens', 'rate_per_million_tokens')]:
            self.assertEqual(roles((qty, rate)), ('quantity_tokens', 'rate_million_tokens'))
        self.assertEqual(roles(('Request count', 'Rate per 1,000 requests')),
                         ('quantity_requests', 'rate_thousand_requests'))
        self.assertEqual(roles(('Quantity (requests)', 'Price / 1K requests')),
                         ('quantity_requests', 'rate_thousand_requests'))
        self.assertEqual(roles(('Requests', 'Price per million tokens')),
                         ('quantity_requests', 'rate_million_tokens'))
        self.assertEqual(roles(('Product', 'Quantity', 'Rate')), ('service', 'quantity', 'rate'))
        for heading in ('Rate', 'List price', 'Rate per thousand tokens', 'Cost / 1,000000 tokens',
                        'Rate per 100 requests', 'Tokens (millions)', 'Unit price in cents'):
            with self.subTest(heading=heading):
                self.assertEqual(roles(('Product', heading)), ('service', ''))


class LineMeanings(TestCase):
    def test_service_names_and_explicit_adjustments(self):
        examples = {
            'charge': ('Cache storage', 'Vector search, Bogotá', 'Café “Norte” — API\nusage',
                       'Reasoning tokens', 'Workspace monthly licenses', 'Assistant v2',
                       'Minimum monthly commitment', 'Overage fees', 'Inference USD'),
            'tax': ('Sales tax', 'VAT 8.5%', 'GST'),
            'discount': ('Discount', 'Volume discount'),
            'credit': ('Service credit', 'Promotional credit', 'Account credit'),
            'reversal': ('Index storage reversal',),
        }
        for role, descriptions in examples.items():
            for text in descriptions:
                with self.subTest(text=text):
                    self.assertEqual(category(text, 'USD'), role)

    def test_reversal_cannot_mask_unsafe_activity(self):
        for text in ('Payment', 'Prior payment', 'Outstanding balance', 'Already paid', 'Total',
                     'Subtotal', 'Credit', 'Tax', 'Storage waived', 'Draft', 'Unused credits',
                     'Usage credits', 'Credit pool', 'Credit remaining', 'Prepaid tokens',
                     'Tax included', 'Account deposit', 'Chargeback', 'Invoice carried forward',
                     'No charge', 'Non-billable', 'Excluded', 'Under dispute', 'Voided'):
            with self.subTest(text=text):
                self.assertEqual(category(text + ' reversal', 'EUR'), '')

    def test_no_hidden_scale_amount_currency_or_status(self):
        for qualifier in ('CAD', '(eur)', '£', 'in cents', 'minor units', 'in thousands',
                          'per request', '1M', 'x1000', '85.20', 'quantity', 'unit cost',
                          'disputed', 'not included', 'excluded', 'waived', 'duplicate',
                          'already credited', 'on hold', 'pro forma', 'pending', 'prior period'):
            with self.subTest(qualifier=qualifier):
                self.assertEqual(category('API calls, ' + qualifier, 'USD'), '')
        for text in ('', '1.0', 'USD', 'VAT 10% disputed', 'Projected discount', 'Credits', 'Tax refund',
                     'Service\u200bcredit', 'Unapplied payment', 'Reversal', 'Invoice total'):
            with self.subTest(text=text):
                self.assertEqual(category(text, 'USD'), '')
