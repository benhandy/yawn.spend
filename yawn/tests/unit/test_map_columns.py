"""Exact grid vocabulary and review-only fields. No settlement decisions."""
import unittest

from evidence import map_grid


BASE = b'Invoice no.,P-143\nCurrency,GBP\n'
BILL = BASE + b'Line item,Amount billed\nCompute,12\nGrand total,12\n'


def roles(raw):
    return [r[0] for r in map_grid.parse(raw)]


class Columns(unittest.TestCase):
    def test_single_and_summary(self):
        source = (b'Tax invoice no.,Supplier name,Currency\nP-143,Brookfield Press,GBP\n'
                  b'Work performed,Net amount\nEditing,10\n'
                  b'Taxes,2\nLess credit,-1\nTotal incl. tax,11\nPlease pay,11')
        self.assertEqual(roles(source), ['context', 'invoice', 'issuer', 'currency', 'header',
                                         'item', 'tax', 'credit', 'total', 'due'])
        self.assertEqual(roles(BILL), ['invoice', 'currency', 'header', 'item', 'total'])

    def test_exact_headings(self):
        for heading in ('Service,Value', 'Description,Price', 'Description,Total',
                        'Description,Qty,Unit cost,Value', 'Description,Unit cost,Total',
                        'Description,Qty,Unit cost,Invoice total', 'Service,Fee,Charge',
                        'Service,Amount billed USD', 'Service,Estimated charges',
                        'Receipt ID,Net amount', 'SKU,Amount', 'Code,Service,Amount'):
            with self.subTest(heading=heading):
                self.assertIsNone(map_grid._heading(dict(enumerate(heading.split(',')))))
        self.assertEqual(roles(BASE + b'Line item,Quantity,Unit cost,Total\n'
                               b'Compute,2,6,12\nTotal,,,12')[-4:], ['qty', 'rate', 'item', 'total'])

    def test_period_checked_for_every_item(self):
        raw = BASE + b'Service provided,Usage month,Fee\nHosting,2026-02,7\nStorage,2026-02,3\nTotal,,10'
        self.assertEqual(roles(raw)[-4:], ['period', 'item', 'item', 'total'])
        for bad in (b'', b'2026-03', b'2026-13', b'Not billed'):
            self.assertIn('unknown', roles(raw.replace(b'2026-02,3', bad + b',3')))

    def test_sku_is_context_and_can_repeat(self):
        raw = BASE + b'SKU,Line item,Charges\nAB-21,Hosting,7\nAB-21,Hosting,3\nTotal,,10'
        rows = map_grid.parse(raw)
        self.assertEqual(rows[3], ['context', 'Record 4 · A · line 4', 'AB-21', 'SKU', ''])
        self.assertEqual([row[4] for row in rows if row[0] == 'item'], ['', ''])
        for bad in (b'USD-12', b'Paid1', b'Void', b'Hold9', b'TAX-2', b'4.50', b'', b'Unknown3'):
            self.assertIn('unknown', roles(raw.replace(b'AB-21', bad)))

    def test_captions_never_supply_ownership(self):
        for label in (b'Brookfield Press', b'Old River AI'):
            self.assertEqual(map_grid.parse(label + b'\n' + BILL)[0],
                             ['caption', 'Record 1 · A · line 1', label.decode(), '', ''])
            self.assertNotIn('issuer', roles(label + b'\n' + BILL))
            self.assertIn('unknown', roles(BILL + label))
        self.assertEqual(roles(b'Brookfield Press Ltd\n' + BILL)[0], 'context')
        for unsafe in (b'No Remittance Required', b'Canadian Dollars', b'GBP Denominated', b'In Pence',
                       b'Draft Statement', b'Payment Suspended', b'Charge Reversed', b'Pending Credit',
                       b'Non Binding', b'Under Investigation', b'Debt Forgiven', b'Disputed Invoice',
                       b'Subject To Review', b'Ignore Figures', b'Do Not Pay', b'Euro Units'):
            with self.subTest(unsafe=unsafe):
                self.assertEqual(roles(unsafe + b'\n' + BILL)[0], 'unknown')

    def test_notices_require_a_complete_assertion(self):
        self.assertEqual(roles(BILL + b'A portion of this invoice is disputed.\n'
                               b'No charges are disputed.\nDispute notice,Customer disputes this invoice.')[-3:],
                         ['dispute', 'context', 'dispute'])
        for text in (b'No charges are disputed. Payment pending.', b'Disputed charge on this invoice GBP 5'):
            self.assertEqual(roles(BILL + text)[-1], 'unknown')

    def test_grid_override_for_delimited_and_json(self):
        class Grid(map_grid._Grid):
            def heading(self, cells):
                return super().heading({i: 'Line item' if label == 'Test label' else label
                                        for i, label in cells.items()})

        for source in (BASE + b'Test label,Amount\nCompute,12',
                       b'{"Currency":"GBP","Items":[{"Test label":"Compute","Amount":12}]}'):
            self.assertEqual(map_grid.parse(source, grid=Grid())[-1][0], 'item')
