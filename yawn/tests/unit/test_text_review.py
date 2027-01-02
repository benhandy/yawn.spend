import json
import unittest

from evidence import claims, trust
from evidence.text_review import review


SOURCE = """From: Private Workshop
Subject: Invoice #M-419
Bill to: Confidential Customer
Currency: EUR

Labour: 18,91
Tool rental: 6,09
Invoice total: 25,00
Opening balance: 3,50
Payments: 8,00
Amount due: 20,50"""


def preview(text, **choices):
    with claims.capture() as amounts:
        view = review(text.encode('utf-8-sig'), choices)
    if view:
        view['trust'] = trust.classify(view)
        claims.bind(view, amounts)
    return view or {}


class TextReviewTests(unittest.TestCase):
    def verified(self, text):
        view = preview(text)
        self.assertTrue(view.get('ready'), view)
        self.assertEqual((view['total'], view['due'], view['currency']), ('25','20.5','EUR'))
        self.assertEqual(view['trust']['state'], 'verified')
        self.assertFalse(view['trust']['paymentAuthorized'])
        return view

    def test_statement_evidence_survives_layout_changes(self):
        layouts = [
            SOURCE.replace('\n', '\r\n'), SOURCE.upper(), SOURCE.replace(': ', '='),
            SOURCE.replace(': ', '   ').replace('From   ','From: ').replace('Subject   ','Subject: ')
            .replace('Bill to   ', 'Bill to: '),
            SOURCE.replace('Labour: 18,91','Labour   €18,91').replace('Tool rental: 6,09','Tool rental | 6,09 EUR'),
            SOURCE.replace('18,91','18.91').replace('6,09','6.09').replace(',00','.00').replace(',50','.50'),
            SOURCE.replace('Amount due: 20,50','The amount due is EUR 20,50.'),
            SOURCE.replace('Invoice total: 25,00','Invoice total: 25,00\nInvoice total: 25,00'),
        ]
        for text in layouts:
            with self.subTest(text=text):
                view = self.verified(text)
                for private in ('Workshop','Confidential','M-419','Labour'):
                    self.assertNotIn(private.lower(), json.dumps(view).lower())
                proof = view['evidence']
                self.assertEqual(proof['locations']['invoice'], 'Line 2')
                self.assertEqual(proof['locations']['bill_to'], 'Line 3')
                cell = next(f for f in proof['spans'] if f['role']=='payable')
                self.assertIn('20',text[cell['start']:cell['end']])
                self.assertEqual(view['normalized']['payment'],'8')
                self.assertTrue(view['assertions'])

    def test_untrusted_html(self):
        rows = ['<tr><td>'+line.replace(': ','</td><td>')+'</td></tr>' for line in SOURCE.splitlines()[5:]]
        html = ('<!DOCTYPE html><html><body><p>Invoice M-419</p><p>Currency: EUR</p>'
                '<table><tr><th>Item</th><th>Amount</th></tr>'+''.join(rows)+'</table></body></html>')
        self.verified(html)
        for change in ('<script>1</script>', '<img src="x">', '<div hidden>Taxes</div>', '<!--Other charges-->'):
            self.assertFalse(preview(html+change).get('ready'))

    def test_approval_cannot_repair_broken_evidence(self):
        for alteration in ('Invoice M-420','Currency: USD','Currency: XYZ','Payments: 8,00',
                           'Reversed payment: 8,00','Unapplied payment: 8,00','Payment pending',
                           'Disputed amount excluded: 0', 'Account balance held', 'Other provider',
                           'Corrected', 'Tax: 12,00','Estimate','Not for payment', '=formula',
                           'Amounts in cents', 'Discount: -1', 'Previous payment: 0'):
            view = preview(SOURCE+'\n'+alteration, numbers='comma', payment='yes')
            self.assertNotIn('due',view,alteration)
        for alteration in ('$6,09', 'USD 6,09', '6.09', '6,09 GBP', '6,09%', '6,09 waived'):
            self.assertNotIn('due', preview(SOURCE.replace('6,09',alteration)), alteration)

    def test_dispute_survives_arithmetic_failure(self):
        disputed = SOURCE+'\nThe customer disputes this invoice.'
        view = self.verified(disputed)
        self.assertEqual(view['trust']['dispute'],'disputed')
        self.assertTrue(view['contested'])
        self.assertEqual(view['warnings'][0]['line'],12)
        for old, new in [('6,09','6,08'),('20,50','20,51'),('25,00','24,95')]:
            broken = preview(disputed.replace(old,new))
            self.assertEqual(broken['trust']['state'],'discrepancy')
            self.assertEqual(broken['trust']['dispute'],'disputed')
            self.assertNotIn('due',broken)
        partial = preview(SOURCE.split('Opening')[0])
        self.assertTrue(partial['trust']['checkedCharges'])
        self.assertFalse(partial['trust']['checkedBalance'])
        self.assertEqual(partial['trust']['state'],'partial')

    def test_no_cross_account_inference_or_concealed_price(self):
        # An unqualified payment with no opening balance could belong to
        # an account, even when exactly one invoice happens to be present.
        text = SOURCE.replace('Opening balance: 3,50\n','').replace('20,50','17,00')
        self.assertNotIn('due', preview(text))
        scoped = text.replace('Payments:', 'Payment applied to this invoice:')
        self.assertEqual(preview(scoped)['due'], '17')
        for alteration in ('Tool rental:=6,09', 'Tool rental: =6,09', 'Tool rental,,6,09',
                           'Tool rental,,6.09', 'Tool rental,6,09', 'Tool rental: +6,09'):
            self.assertNotIn('due', preview(SOURCE.replace('Tool rental: 6,09', alteration)))

    def test_numeric_answers_expire(self):
        text = 'Invoice #Q-4\nCurrency: EUR\nHosting: 1.230\nInvoice total: 1.230\nDue: 1.230'
        view = preview(text)
        self.assertNotIn('total',view)
        question = view['items'][0]['question']
        self.assertEqual(question['key'],'numbers')
        for option in question['options']:
            choice = option['value']
            result = preview(text,numbers=choice)
            self.assertEqual(result['due'],'1.23' if option['convention']=='dot' else '1230')
            self.assertNotIn('due',preview(text.replace('#Q-4','#Q-5'), numbers=choice))

    def test_extension_and_adjustments_checked_independently(self):
        text = ('Invoice Q-12 (USD)\nDescription  Qty  Unit price  Amount\n'
                'Travel      2    10.50       21.00\n'
                'Subtotal: 21.00\nTax: 1.80\nInvoice credit: -0.30\n'
                'Invoice total: 22.50\nOpening balance: 0\nPayments: 5\nDue: 17.50')
        self.assertEqual(preview(text)['due'],'17.5')
        for before,after in [('10.50','11.00'),('1.80','1.81'),('-0.30','0.30'),('21.00','21.01')]:
            self.assertNotIn('due',preview(text.replace(before,after)))
