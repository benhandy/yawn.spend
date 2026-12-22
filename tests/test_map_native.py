"""Synthetic plain-text bills. Exercise the adapter with the ordinary grid."""
import re
import unittest

from evidence import map_grid, map_native, tables


BILL = """  Invoice #B-98
Currency EUR
Billing period: 2025-03

    Service   Line amount
    Café hosting       3,10
    Storage            3,10

Invoice total 6,20
Amount due: 6,20"""


def read(text):
    grid = map_grid._Grid()
    if map_native.scan(text.encode('utf-8-sig'), grid):
        return grid.finish()
    return []


class Native(unittest.TestCase):
    def blocked(self, text):
        try:
            rows = read(text)
        except tables.Invalid:
            return
        self.assertTrue(not rows or any(r[0] == 'unknown' for r in rows), rows)

    def test_locations_use_unicode_columns_and_physical_lines(self):
        for sep in ('\n', '\r', '\r\n', '\u2028'):
            text = BILL.replace('\n', sep)
            rows = read(text)
            self.assertEqual([r[0] for r in rows],
                             'invoice currency period header item item total due'.split())
            self.assertEqual(rows[4][1], 'Line 6 · 24–27')
            self.assertEqual(rows[5][1], 'Line 7 · 24–27')
            for _, loc, value, _, _ in rows:
                match = re.fullmatch(r'Line (\d+) · (\d+)–(\d+)', loc)
                line, first, last = map(int, match.groups())
                self.assertEqual(text.splitlines()[line-1][first-1:last], value)

    def test_colon_columns_receipts_and_repeated_amounts(self):
        rows = read("""Invoice number: XK-21
Currency: USD
Description: Amount
Design work: 5.00
Invoice total: 5.00
Receipts
Receipt ID  Invoice number  Amount
R-72  XK-21  5.00
R-73  XK-22  5.00""")
        self.assertEqual([r[0] for r in rows],
                         'invoice currency header item total context context receipt receipt'.split())
        self.assertEqual([r[4] for r in rows[-2:]], ['XK-21', 'XK-22'])

    def test_priced_controls_and_empty_columns(self):
        text = """Invoice number: XB-89
Currency: USD
Description|Units|Unit price|Line amount
Hosting|2|2|4
Subtotal|||4
Invoice total: 4"""
        for sep in (' | ', '\t'):
            bill = text.replace('|', sep)
            rows = read(bill)
            self.assertEqual([r[0] for r in rows], 'invoice currency header qty rate item subtotal total'.split())
            self.assertNotEqual(rows[3][1], rows[4][1])
            for wrong in ('Subtotal|4||', 'Subtotal||4|', 'Subtotal|4', 'Subtotal   4',
                          'Subtotal 4', 'Subtotal:       4', 'Subtotal|1||4'):
                with self.subTest(sep=sep, wrong=wrong):
                    self.blocked(text.replace('Subtotal|||4', wrong).replace('|', sep))

    def test_no_implicit_shift_even_when_amount_precedes_price(self):
        text = """Invoice: M-94
Currency: USD
Service  Amount  Qty  Unit rate
Hosting  4  2  2
Invoice total: 4"""
        self.assertEqual(read(text)[-1][0], 'total')
        self.blocked(text.replace('total:', 'total '))

    def test_every_part_matters(self):
        for extra in ('\nAnother amount  7', '\nInvoice: Q-8', '\nUnapplied payment: 30',
                      '\nDraft', '\n|||', '\n=FORMULA()', '\nUnknown    4   8'):
            self.blocked(BILL + extra)
        for line in ('Storage  9  3,10', 'Storage\t9 | 3,10', 'Storage: 9  3,10'):
            self.blocked(BILL.replace('Storage            3,10', line))

    def test_defer_other_formats_and_apply_bounds(self):
        for raw in (b'{}', b'<p>Invoice: B-4</p>', b'\xff', b'Service,Amount\nA,1', b'No table',
                    b'Subject: Invoice\n' + BILL.encode(), BILL.encode() + b'\x00',
                    BILL.encode() + b' ' * 512000):
            self.assertFalse(map_native.scan(raw, map_grid._Grid()))
        for extra in ('a' * 4097, '\n' * 8192, 'a|' * 129):
            with self.assertRaises(tables.Invalid):
                read(BILL + '\n' + extra)
