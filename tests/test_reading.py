from unittest import TestCase
from evidence.ordinary import review


TEXT = (b"Invoice #EX-703 (USD)\nCompute: 37.80\nStorage: 2.20\n"
        b"Invoice total: 40.00\nOpening balance: 3.00\nPayments: 5.00\nAmount due: 38.00\n")


class Reading(TestCase):
    def test_traced_statement_and_dispute(self):
        view, follow = review([TEXT + b'The customer disputes this invoice.'])
        self.assertTrue(view['trust']['checkedBalance'])
        self.assertEqual((view['total'], view['due'], view['printedDue']), ('40','38','38'))
        self.assertEqual(view['trust']['dispute'], 'disputed')
        self.assertFalse(view['trust']['paymentAuthorized'])
        self.assertIsNone(follow)
        self.assertNotIn('EX-703', str(view))
        self.assertEqual(view['warnings'][0]['line'], 8)
        self.assertTrue(any(f['source']=='Line 7' and f['role']=='balance'
                            for f in view['evidence']['facts']))

    def test_decimal_comma_is_not_a_table_delimiter_in_an_email(self):
        raw = TEXT.replace(b'.', b',').replace(b'Invoice #', b'From: Workshop\nSubject: Invoice #')
        v, _ = review([raw])
        self.assertEqual(v['printedDue'], '38')
        self.assertTrue(v['trust']['checkedBalance'])

    def test_refusal_preserves_prose_warning(self):
        view, _ = review([TEXT + b'Unexplained deduction: 6.00\nThis invoice is in dispute.'])
        self.assertEqual(view['trust']['dispute'], 'disputed')
        self.assertFalse(view['trust']['checkedBalance'])
        self.assertNotIn('due', view)

    def test_existing_account_rejection_cannot_be_reinterpreted(self):
        raw = (b'Invoice number,A7\nCurrency,USD\nDescription,Quantity,Rate,Amount\n'
               b'Compute,4,25,100\nSubtotal,100\nPayment applied to this invoice,30\nClosing balance,70')
        view, _ = review([raw])
        self.assertFalse(view['ready'])
        self.assertNotIn('due', view)

    def test_control_and_amount_change(self):
        for raw in [TEXT.replace(b'38.00',b'38.01'), TEXT.replace(b'37.80',b'37.90'),
                    TEXT.replace(b'2.20',b'=2.20'), TEXT+b'Other invoice: 38.00']:
            v, _ = review([raw])
            self.assertFalse(v['trust']['checkedBalance'])
            self.assertNotIn('due', v)
