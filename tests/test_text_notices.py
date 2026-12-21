import json
import unittest

from evidence.text_notices import notices


class TextNoticesTests(unittest.TestCase):
    def test_independent_of_structure(self):
        for phrase in ('Status: disputed', 'We dispute this charge.', 'An open dispute remains.',
                       'The buyer disputes the invoice.', 'This charge is contested.',
                       'Invoice in dispute', 'Dispute status: OPEN', 'A dispute is pending.'):
            data = '🔒 unknown header\r\n\t' + phrase + '\nmissing sections'
            result = notices(data.encode('utf-8-sig'))
            self.assertEqual(result['dispute'], 'disputed', phrase)
            fact, = result['warnings']
            self.assertEqual(fact['line'], 2)
            self.assertEqual(data[fact['start']:fact['end']].strip(), phrase)
            self.assertNotIn(phrase, json.dumps(result))

    def test_html_location_and_plain_status(self):
        data = '<body>\n<p>Dispute status: <b>disputed</b></p></body>'
        fact, = notices(data.encode())['warnings']
        self.assertEqual(data[fact['start']:fact['end']], 'Dispute status: <b>disputed</b>')
        self.assertEqual(fact['line'], 2)
        for phrase in ('Dispute status: undisputed', 'No open disputes',
                       'This invoice is not disputed', 'We do not dispute this invoice.'):
            result = notices(phrase.encode())
            self.assertEqual(result['dispute'], 'undisputed')
            self.assertEqual(result['warnings'], [])

    def test_context_does_not_prove_an_open_dispute(self):
        for phrase in ('How to dispute a charge', 'A previous dispute was resolved.',
                       'If disputed, contact support.', 'You may dispute this invoice.',
                       'The disputed charge has been settled.', 'Prior invoice disputed',
                       'Please pay any undisputed balance.', 'Are these charges disputed?',
                       'Disputed charges must be reported in writing.', 'Dispute status: closed',
                       'For help with disputed charges, contact billing.'):
            self.assertEqual(notices(phrase.encode())['warnings'], [], phrase)

    def test_headings_never_establish_a_current_status(self):
        for delimiter in (',','\t',';','|','   '):
            for column in ('Disputed','"Disputed"','Is disputed','Disputed amount','Undisputed'):
                head = delimiter.join(('Invoice ID','Currency','Line ID','Line amount',column))
                for flag in ('','No','unknown','false'):
                    text = head + '\n' + delimiter.join(('F3','USD','1','99.90',flag))
                    self.assertEqual(notices(text.encode())['dispute'], 'unknown', text)
        for text in ('Disputed\nno', 'Disputed charges', 'Disputed amount: USD 0.00',
                     'Disputed charges are subject to review.', 'For disputed items, call billing.'):
            self.assertEqual(notices(text.encode())['warnings'], [], text)
        for text in ('Dispute status,disputed','Disputed\tyes','Disputed amount: USD 45'):
            self.assertEqual(notices(text.encode())['dispute'], 'disputed', text)

    def test_qualified_column_names_are_not_reports(self):
        for field in ('Line disputed','Item disputed','Charge disputed','Invoice disputed'):
            raw = f'Invoice number,Service,Line amount,{field}\nI2,Storage,2.80,no'.encode()
            self.assertFalse(notices(raw)['warnings'])

    def test_warnings_have_no_financial_effect(self):
        rows = ('Pending credit', 'Payment not applied', 'Refund awaiting approval',
                'Outstanding adjustment', 'Payment reversed', 'Duplicate invoice reference',
                'Invoice voided', 'Revised invoice', 'Provisional total', 'Missing schedule',
                'Overpayment', 'Charge under investigation')
        result = notices('\n'.join(rows).encode())
        self.assertEqual(len(result['warnings']), len(rows))
        self.assertEqual(result['dispute'], 'unknown')
        self.assertNotIn('amount', json.dumps(result))

    def test_bounded_and_explicitly_incomplete(self):
        for raw in (b'\0Disputed', b'\xff', b'', b'a'*512_001, b'%PDF-1\nDisputed'):
            self.assertEqual(notices(raw), dict(dispute='unknown', coverage='unreadable', warnings=[]))
        self.assertEqual(len(notices(b'Status: disputed\n'*500)['warnings']), 40)
