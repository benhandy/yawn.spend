"""Teaching must account for every column without inspecting amounts."""
import unittest

from evidence.teach_columns import heading


def columns(*names):
    return heading(dict(enumerate(names)))


class ScheduleColumns(unittest.TestCase):
    def test_whole_phrases_and_sparse_columns(self):
        for service, amount in [('Workstream', 'Work value'), ('Task', 'Service extension'),
                                ('Delivery route', 'Hire cost'), ('Site visit', 'Actual metered spend'),
                                ('Product / service', 'Line total')]:
            with self.subTest(service=service, amount=amount):
                self.assertEqual(heading({8: service, 3: amount}), {'service': 8, 'amount': 3})

    def test_priced_schedule_with_context(self):
        self.assertEqual(columns('Ticket', 'Line amount', 'Task', 'Units', 'Unit', 'Unit fee',
                                 'List rate', 'Currency', 'Invoice #', 'SKU', 'Team', 'Dispute status'),
                         dict(line_id=0, amount=1, service=2, qty=3, unit=4, rate=5, list_price=6,
                              currency=7, invoice=8, sku=9, allocation=10, status=11))

    def test_pricing_required(self):
        for label in ('Value', 'Total price', 'Contract consideration', 'Spend booked'):
            self.assertEqual(columns('Work', label, 'Hours', 'Rate'),
                             dict(service=0, amount=1, qty=2, rate=3))
            self.assertIsNone(columns('Work', label))
        for extra in [('Qty',), ('Rate',), ('List price',), ('Unit',), ('Qty', 'List rate')]:
            self.assertIsNone(columns('Task', 'Fee', *extra))

    def test_no_partial_or_ambiguous_mapping(self):
        for extra in ('Units', 'Count', 'Requests', 'Unit cost', 'Price', 'Retail price',
                      'Service', 'Tax', 'Notes', 'Label', 'Other', 'Value', 'Work value', ''):
            with self.subTest(extra=extra):
                self.assertIsNone(columns('Task', 'Qty', 'Rate', 'Amount', extra))
        for label in ('Payment amount', 'Receipt amount', 'Applied amount', 'Amount due',
                      'Total', 'Invoice total', 'Total cost', 'Subtotal', 'Excl tax amount',
                      'Estimated cost', 'Budget value', 'Unbilled amount', 'Price', 'Units',
                      'Amount USD', 'Cost (cents)', 'Unknown', 'Line amount / Rate'):
            with self.subTest(label=label):
                self.assertIsNone(columns('Task', 'Qty', 'Rate', label))

    def test_translation_must_agree(self):
        self.assertEqual(columns('Trabajo / Work', 'Units / Unidades', 'Tarifa / Rate',
                                 'Importe / Amount'), dict(service=0, qty=1, rate=2, amount=3))
        for label in ('Pago / Amount', 'Tarifa / Amount', 'Amount / Importe / Tax', '/ Amount'):
            self.assertIsNone(columns('Work', 'Qty', 'Rate', label))
