"""Review candidates are source facts. Only the verifier can settle them."""
import re
import unittest

from evidence import charges, tables
from evidence.map_text import parse


BILL = """Invoice #S-217
Currency: EUR
Account: A-4
Billing period: 2026-03

Description          Line charge
Café hosting               12,10
Storage                    12,10

Invoice total: 24,20
Opening balance: 3,00
Payments received: 2,00
Amount due: 25,20"""


def rows(text):
    return parse(text.encode('utf-8-sig'))


def roles(text):
    return [row[0] for row in rows(text)]


class TextMapping(unittest.TestCase):
    def check_spans(self, text):
        results = rows(text)
        lines = text.splitlines()
        selected = set()
        for row in results:
            self.assertEqual(len(row), 5)
            self.assertTrue(all(type(v) is str for v in row))
            role, location, value, _, _ = row
            self.assertNotEqual(role, 'unknown', row)
            match = re.fullmatch(r'Line (\d+) · (\d+)–(\d+)', location)
            line, left, right = map(int, match.groups())
            self.assertEqual(value, lines[line-1][left-1:right], row)
            for index in range(left, right+1):
                self.assertNotIn((line, index), selected)
                selected.add((line, index))
        return results

    def blocked(self, text):
        try:
            discovered = roles(text)
        except charges.Invalid as exc:
            self.assertNotIn('S-217', str(exc))
            self.assertNotIn('Café', str(exc))
            return
        self.assertTrue(not discovered or 'unknown' in discovered, text)

    def test_repeated_headings_and_equal_amounts_have_distinct_locations(self):
        for newline in ('\n', '\r\n', '\r'):
            statement = BILL.replace('Storage', 'Description    Line charge\nStorage')
            result = self.check_spans(statement.replace('\n', newline))
            self.assertEqual([r[0] for r in result],
                             'invoice currency account period header item context item total opening paid due'.split())
            self.assertEqual(result[5][1:], ['Line 7 · 28–32', '12,10', 'Café hosting', ''])
            self.assertEqual(result[7][1:], ['Line 9 · 28–32', '12,10', 'Storage', ''])

    def test_email_narrative_and_adjacent_controls(self):
        statement = """Your 2026-04 bill from Blue Mill
Invoice S-42 for account A-2. All amounts are in EUR.
Your charges were storage (EUR 4.20), support (EUR 4.20), service credit (EUR -1.00), tax (EUR 0.50).
Your invoice total is EUR 7.90. Your previous balance was EUR 1.00.
We applied a payment of EUR 3.00. Your balance due is EUR 5.90."""
        result = self.check_spans(statement)
        self.assertEqual([r[0] for r in result],
                         'period issuer invoice account currency item item credit tax total opening paid due'.split())
        for change in ('support (GBP 4.20)', 'support (EUR 4.20), other fees', 'support 4.20',
                       'support (EUR 4.20) ignored', 'support (EUR 4.20) (EUR 1.00)'):
            self.blocked(statement.replace('support (EUR 4.20)', change))

    def test_numbered_leaders_metadata_and_scale_remain_literal(self):
        text = """From: Blue Mill
Subject: Invoice #C-180
Bill to: Cedar Partners
Currency: KWD
Items
0. Hosting .... 1.210
1. Storage .... 1.210
Service subtotal: 2.420
Credit applied: 0.010
Payment applied to this invoice: 1.000
Invoice total: 2.410
Closing balance due: 1.410"""
        result = self.check_spans(text)
        self.assertEqual([r[0] for r in result],
                         'issuer invoice context currency context item item subtotal credit invoice_paid total closing'.split())
        self.assertEqual([(r[2], r[4]) for r in result if r[0] == 'item'], [('1.210', '0'), ('1.210', '1')])
        self.blocked(text + '\nBill to: Other Group')

    def test_no_amount_based_receipt_linking(self):
        ref = 'Receipt R-71 applied to invoice S-217: 2,00'
        other = 'Receipt R-72 applied to invoice F-4: 2,00'
        none = 'Receipt R-73: 2,00'
        text = BILL.replace('Payments received: 2,00', '\n'.join([ref, other, none]))
        result = self.check_spans(text)
        self.assertEqual([(r[3], r[4]) for r in result if r[0] == 'receipt'],
                         [(ref[:-6], 'S-217'), (other[:-6], 'F-4'), (none[:-6], '')])
        for receipt in ('R-71', 'r-71', 'UNKNOWN', '0', 'RCPT-000', 'TBD', 'TBD-2'):
            with self.subTest(receipt=receipt), self.assertRaises(charges.Invalid):
                rows(text.replace('R-73', receipt))
        self.blocked(text.replace('Invoice #', 'Statement #'))

    def test_static_html_markup_and_original_coordinates(self):
        html = """<!DOCTYPE html><html><body>
<p>Invoice: S-207</p><table>
<tr><th>Service</th><th>Amount (EUR)</th></tr>
<tr><td>Caf&eacute; hosting</td><td><b>€12.00</b></td></tr>
<tr><td>Support</td>
<td>12.00</td></tr><tr><td>Invoice total</td><td>24.00</td></tr>
</table></body></html>"""
        result = self.check_spans(html)
        self.assertEqual([r[0] for r in result], 'invoice header currency item item total'.split())
        self.assertEqual(result[3][3], 'Café hosting')
        for change in ('<script>1</script>', '<img src="a">', '<p hidden>Fee 5</p>', '<!--fee-->',
                       '<p>Other amount: 5</p>', '<iframe></iframe>', '<table>', '<style></style>'):
            self.blocked(html + change)
        for change in ('1<i>2</i>.00', '12.&#x30;0', '12&#x202e;.00', '12.00</td><td>6.00'):
            self.blocked(html.replace('€12.00', change))

    def test_unparsed_evidence_is_never_dropped(self):
        for extra in ('Draft', 'Provisional invoice', 'Invoice canceled', 'Other issuer',
                      'This is an estimate.', 'Status: pending', 'Credit reversal: -5',
                      'Disputed amount excluded: 1', 'Receipt R-40 reversed: 2',
                      'Account: B-9', 'Invoice: X-312', 'Statement #X-312', 'Currency: USD',
                      'Billing period: 2026-05', 'Currency: XYZ', 'Draft invoice S-217',
                      'From: 120', 'Payment not applied: 2', 'Other: 0', 'Previously paid: 2'):
            with self.subTest(extra=extra):
                self.blocked(BILL + '\n' + extra)
        for line in ('Service  Qty  Rate  Amount', 'Storage   12   4.75   57',
                     'Storage: +12,10', 'Quota: 5', 'Storage - 12,10', 'Possible fee 12,10',
                     'Storage $12,10', 'Storage 12,10 USD', 'Storage €2 12,10', 'Credit: 12,10',
                     'Quantity 12,10', 'Optional support 12,10', 'Storage: =12,10',
                     'Storage  20  12,10', 'Account S-217   12,10', 'Unallocated credit 12,10',
                     'Deduction: 12,10', 'Unrelated charge 12,10', 'Under investigation 12,10',
                     'Unit charge: 12,10', 'Amount in cents: 12', 'Usage rate: 1200'):
            with self.subTest(line=line):
                self.blocked(BILL.replace('Storage                    12,10', line))

    def test_repeated_controls_and_missing_totals_retained_for_verification(self):
        self.assertEqual(roles(BILL + '\nInvoice total: 24,20').count('total'), 2)
        self.assertEqual(roles(BILL + '\nInvoice total: 24,21').count('total'), 2)
        self.assertNotIn('total', roles(BILL.replace('Invoice total: 24,20', '')))
        self.assertEqual(roles(BILL.replace('Storage', 'Credit reversal'))[6], 'item')

    def test_warning_does_not_require_an_amount_or_success(self):
        for note in ('The customer disputes this invoice.', 'Dispute status: Open',
                     'This invoice is in dispute.', 'Disputed: Yes'):
            self.assertIn('dispute', roles(BILL + '\nUnknown\n' + note))
        for note in ('Disputed: No', 'Dispute status: Resolved', 'No charges are disputed.',
                     'This invoice is not in dispute.', 'The dispute was closed.'):
            self.assertEqual(roles(BILL + '\n' + note)[-1], 'context')
        self.assertEqual(rows(BILL + '\nThe customer disputes this invoice and asks for review.')[-1][::4],
                         ['unknown', 'dispute'])

    def test_bounds_and_other_formats(self):
        for data in (b'[]', b'%PDF', b'\xff', b'PK\x03\x04', b'{}', b'not a table',
                     BILL.encode() + b'\x00', BILL.encode() + b' ' * 512000):
            self.assertEqual(parse(data), [])
        with self.assertRaises(charges.Invalid):
            rows(BILL + '\n' + 'x' * (tables.MAX_LENGTH + 1))
        with self.assertRaises(charges.Invalid):
            rows(BILL + '\n---' * 8192)
