"""Synthetic multi-section invoices, with changes that preserve the arithmetic."""
from itertools import permutations
import unittest

from benchmark.workbook import workbook
from evidence import sections, tables
from evidence.ordinary import review


def read(raw, **answers):
    return review([raw], {'0': answers})[0]


COVER = [['Invoice ID', 'I2'], ['Bill to', 'North Lake'], ['Currency', 'USD'],
         ['Tax amount', 3], ['Invoice total', 30], ['Balance due', 24]]
ITEMS = [['Invoice ID', 'Line ID', 'Service', 'Line amount'],
         ['I2', 'A', 'Hosting', 18], ['I2', 'B', 'Storage', 9]]
PAID = [['Invoice ID', 'Receipt ID', 'Currency', 'Payment amount'],
        ['I2', 'P7', 'USD', 3], ['I2', 'P8', 'USD', 3]]


def packet(cover=COVER, items=ITEMS, payments=PAID, **extra):
    return workbook({'Cover': cover, 'Items': items, 'Receipts': payments, **extra})


class Sections(unittest.TestCase):
    def verified(self, raw, **answers):
        result = read(raw, **answers)
        self.assertTrue(result['trust']['checkedBalance'], result)
        self.assertEqual((result['total'], result['due'], result['currency']), ('30', '24', 'USD'))
        self.assertEqual(result['normalized']['payment'], '6')
        self.assertNotIn('North Lake', str(result))
        return result

    def held(self, raw):
        result = read(raw)
        self.assertFalse(result['trust']['checkedBalance'], result)
        self.assertNotIn('due', result)
        self.assertNotIn('question', result['items'][0])

    def test_cover_and_footer(self):
        raw = (b'Invoice ID,I2\nCurrency,USD\nBill to,North Lake\n\n'
               b'SKU,Service,Line Amount\nA,Hosting,20\nA,Storage,10\n\n'
               b'Invoice total,30\nPayments received,6\nAmount due,24')
        self.verified(raw)
        ledger = sections.read(tables.read(raw))
        self.assertEqual(ledger.lines[0]['amount'].source, 'Sheet 1 · row 6 · column C')
        self.assertEqual([cell.source for cell in ledger.controls['paid']], ['Sheet 1 · row 10 · column B'])
        for change in (raw + b'\nRefund,1', raw.replace(b'SKU', b'Line ID'),
                       raw + b'\nPayments received,6', raw.replace(b'30', b'31'),
                       raw.replace(b'6\nAmount', b'8\nAmount'), raw.replace(b'SKU', b'Obsolete')):
            self.held(change)

    def test_vertical_charges(self):
        raw = (b'Label,Value\nInvoice number,B1\nCurrency,USD\nCharge Amount,13\nCharge Amount,17\n'
               b'Invoice total,30\nAmount paid,6\nBalance due,24')
        result = self.verified(raw)
        self.assertEqual(result['normalized']['charges'], 2)
        self.assertEqual(result['trust']['facts']['account'], 'unknown')
        self.held(raw.replace(b'13', b'15').replace(b'17', b'15'))
        self.held(raw.replace(b'Charge Amount', b'Credit units', 1))
        self.held(raw.replace(b'Currency', b'Invoice ID,B1\nCurrency'))

    def test_same_sheet_tables(self):
        raw = (b'Account statement,North Lake\nInvoice ID,Invoice total,Due,Currency,Payment amount\n'
               b'I2,30,24,USD,6\n\nService,Invoice ID,Charge Amount\nStorage,I2,30')
        self.verified(raw)
        self.held(raw.replace(b'Storage,I2', b'Storage,I3'))
        self.held(raw.replace(b'Service,Invoice ID', b'Service,Invoice number'))
        self.held(raw + b'\n\nTax due,5')

    def test_scope_and_order(self):
        sheets = {'Cover': COVER, 'Line items': ITEMS, 'Payments': PAID}
        for order in permutations(sheets):
            result = self.verified(workbook({title: sheets[title] for title in order}))
            self.assertEqual(result['normalized']['tax'], '3')
        ledger = sections.read(tables.read(packet()))
        self.assertEqual(ledger.receipts[1].source, 'Sheet 3 · row 3 · column D')
        self.assertIsInstance(ledger.receipts[0].text, tables.SheetNumber)
        self.verified(workbook({'Items': ITEMS, 'Summary': COVER + [['Payment amount', 6]]}))

    def test_credit_and_receipt_checks(self):
        head = [['Currency', 'Invoice ID', 'Invoice Total', 'Amount Due', 'Tax amount', 'Credit amount'],
                ['USD', 'I2', 30, 24, 5, 2]]
        result = self.verified(packet(cover=head))
        self.assertEqual(result['normalized']['credit'], '2')
        self.held(packet(cover=head, payments=PAID[:2]))
        self.held(packet(cover=head + [['Invoice credit', '-2']]))
        self.held(packet(cover=COVER + [['Payment amount', 7]]))

    def test_no_link_by_money(self):
        for row in (['I3', 'P7', 'USD', 3], ['I2', 'p8', 'USD', 3], ['I2', 'P7', 'EUR', 3],
                    ['unknown', 'P7', 'USD', 3], ['', 'P7', 'USD', 3]):
            self.held(packet(payments=[PAID[0], row, PAID[2]]))
        self.held(packet(items=[row[1:] for row in ITEMS]))
        self.held(packet(items=[row + [v] for row, v in zip(ITEMS, ['Currency', 'USD', 'GBP'])]))
        self.held(packet(cover=COVER + [['Account ID', 'C2']]))
        self.held(packet(payments=[['Invoice Number', *PAID[0][1:]], *PAID[1:]]))
        self.held(packet(payments=[['Invoice ID', 'Receipt ID', 'Currency', 'Payment amount', 'Refund'],
                                   ['I2', 'P7', 'USD', 6, 1]]))
        self.held(packet(Settlement=[['Net adjustment', 2]]))
        self.held(packet(Excluded=ITEMS))

    def test_unlinked_receipt_is_provisional(self):
        for payments in ([PAID[0], ['', 'P8', 'USD', 6]], [PAID[0][1:], ['P8', 'USD', 6]],
                         [[*PAID[0][1:], 'Invoice ID'], ['P8', 'USD', 6]]):
            raw = packet(payments=payments)
            first = read(raw)
            self.assertNotIn('due', first)
            question = first['items'][0]['question']
            self.assertEqual(question['key'], 'payment')
            token = question['options'][0]['value']
            self.verified(raw, payment=token)
            declined = read(raw, payment='separate')
            self.assertFalse(declined['ready'])
            self.assertNotIn('due', declined)
            self.assertNotIn('total', declined)
            self.assertIn('Receipt', {r['label'] for r in declined['items'][0]['references']})
            replacement = packet(payments=[PAID[0][1:], ['P9', 'USD', 6]])
            self.assertNotIn('due', read(replacement, payment=token))
        self.held(packet(payments=[PAID[0][1:], ['P8', 'EUR', 6]]))
        self.held(packet(payments=[PAID[0], ['I3', 'P8', 'USD', 6]]))
        self.held(packet(payments=[PAID[0][1:], ['P8', 'USD', 4]]))

    def test_contradictory_total_preserves_separate_dispute(self):
        raw = (b'Invoice number,O1\nCurrency,USD\nService,Charge amount,Disputed\nStorage,30,yes\n'
               b'Invoice total,31\nBalance due,30')
        result = read(raw)
        self.assertEqual(result['trust']['dispute'], 'disputed')
        self.assertFalse(result['trust']['checkedBalance'])

    def test_single_register_not_claimed(self):
        simple = b'Invoice ID,Currency,Invoice total,Due,Service,Amount\nX,USD,8,8,Hosting,8'
        self.assertIsNone(sections.read(tables.read(simple)))

    def test_account_caption_cannot_disagree_with_the_recipient(self):
        raw = (b'Account statement,East Company\nInvoice,I9\nBill to,West Company\nCurrency,USD\n'
               b'Service,Line Amount\nCompute,24\nInvoice total,24\nAmount due,24')
        self.held(raw)
        self.assertEqual(read(raw.replace(b'West',b'East'))['due'],'24')

    def test_sheet_title_cannot_reclassify_payments_as_charges(self):
        for name in ['Receipts','Payments','Payment Register','Payment Summary']:
            self.held(workbook({'Cover': COVER[:-1] + [['Balance due',30]],name: ITEMS}))
