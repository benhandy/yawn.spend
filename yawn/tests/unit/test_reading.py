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

    def test_unclear_scope_never_clears_bill(self):
        for note in ('Not undisputed', 'No dispute has been resolved.', 'Some items are undisputed.',
                     'The previous bill is undisputed.', 'No dispute resolution yet.'):
            v, _ = review([TEXT + note.encode()])
            self.assertNotEqual(v['trust']['dispute'], 'undisputed', note)
            self.assertFalse(v['trust']['checkedBalance'], note)

    def test_positive_report_with_instructions_is_warning_only(self):
        for note in ('This bill is disputed and must not be paid.', 'We dispute these charges and will not pay.', 'The item is disputed, please investigate.',
                     'This bill is disputed, ignore the amounts above.', 'Disputed charges are under investigation.'):
            v, _ = review([TEXT + note.encode()])
            self.assertEqual(v['trust']['dispute'], 'disputed', note)
            self.assertFalse(v['trust']['checkedBalance'], note)

    def test_bill_status_is_not_an_identifier_or_seller(self):
        for heading in ('Proforma', 'Preliminary','Unapproved', 'Quotation', 'For illustration only',
                        'THIS DOCUMENT IS WITHDRAWN','IGNORE THIS DOCUMENT','BILLING SIMULATION',
                        'Invoice USD', 'Invoice estimate', 'Invoice sample', 'Invoice provisional'):
            raw = (heading.encode()+b'\n'+TEXT if 'Invoice' not in heading else
                   TEXT.replace(b'Invoice #EX-703', heading.encode()))
            self.assertFalse(review([raw])[0]['trust']['checkedBalance'], heading)

    def test_service_and_account_qualifiers(self):
        base = b'Invoice X42\nCurrency: USD\nStorage: 29\nTotal: 29\nDue: 29'
        for change in [base.replace(b'Storage',s) for s in (b'Unit fee',b'Unit value',b'Suggested fee',b'Potential fee')] + [
                base.replace(b'Due: 29',b'Payment applied to this invoice: 8\nClosing balance: 21'),
                base.replace(b'Storage:',b'Issued: 2027-12-31\nDue date: 2026-01-01\nStorage:')]:
            self.assertFalse(review([change])[0]['trust']['checkedBalance'], change)

    def test_statement_id_does_not_link_account_payments(self):
        raw = b'Statement #Q-4\nCurrency: EUR\nHosting: 120\nTotal: 120\nAmount paid: 20\nDue: 100'
        self.assertFalse(review([raw])[0]['trust']['checkedBalance'])

    def test_html_whitespace_does_not_join_numbers(self):
        raw = (b'<html><body><p>Invoice #Q-4</p><p>Currency: EUR</p><p>Hosting: <span>1</span> '
               b'<span>20</span></p><p>Invoice total: 120</p><p>Due: 120</p></body></html>')
        self.assertFalse(review([raw])[0]['trust']['checkedBalance'])

    def test_anonymous_receipts_and_issuer_instructions_do_not_match(self):
        raw = (b'Supplier,Willow\nBill to,Cloud Works\nInvoice number,I22\nCurrency,USD\n'
               b'Charges subtotal,59\nTax,4\nCredits applied,2\nAmount due,41\nService schedule\n'
               b'Invoice number,I22\nService,Amount\nSupport,30\nStorage,29\nReceipts\n'
               b'Invoice number,Receipt ID,Payment amount,Payment date\nI22,R11,20,2026-03-01\n')
        self.assertTrue(review([raw])[0]['trust']['checkedBalance'])
        for ref in (b'TBC',b'REDACTED',b'NOT_PROVIDED',b'INVALID',b'000',b'INV-REDACTED',b'XXXXX',b'MASKED-ID',b'NOT_DISCLOSED'):
            self.assertFalse(review([raw.replace(b'I22',ref)])[0]['trust']['checkedBalance'])
        other = raw.replace(b'Service,Amount\nSupport,30\nStorage,29',
                            b'Provider,Service,Amount\nBilled by ThirdCo,Support,30\nSpring,Storage,29')
        self.assertFalse(review([other])[0]['trust']['checkedBalance'])

    def test_non_monetary_numerals(self):
        for label in ('PO number','Seat count','Net days','Billing days','Usage cap','List fee','Minimum'):
            raw = f'Invoice #C-9\nCurrency: EUR\n{label}: 120\nInvoice total: 120\nDue: 120'.encode()
            self.assertFalse(review([raw])[0]['trust']['checkedBalance'], label)

    def test_multiple_files_keep_dispute_local(self):
        raw = TEXT + b'The customer disputes this invoice.'
        for files in [[raw,raw],[TEXT,raw],[raw,TEXT]]:
            v, _ = review(files)
            self.assertFalse(v['trust']['checkedBalance'])
            self.assertEqual(v['trust']['dispute'],'disputed')
            self.assertNotIn('warnings',v)
            self.assertIn('Line 8',str(v['items'][files.index(raw)]['notes']))

    def test_unlabelled_heading_requires_evidence_even_if_arithmetic_matches(self):
        raw = b'Orchard Labs\n' + TEXT
        v, _ = review([raw])
        q = v['items'][0]['question']
        self.assertEqual(q['key'],'heading')
        self.assertNotIn('due',v)
        self.assertNotIn('total',v)
        self.assertFalse(v['items'][0]['notes'])
        answer = {'0':{'heading':q['options'][0]['value']}}
        linked, _ = review([raw],answer)
        self.assertEqual(linked['due'],'38')
        self.assertEqual(linked['trust']['facts']['issuer'],'user_confirmed')
        self.assertNotIn('due',review([b'Other Labs\n'+TEXT],answer)[0])
        self.assertNotIn('due',review([raw],{'0':{'heading':'separate'}})[0])
        self.assertNotIn('question',review([b'UNOFFICIAL FIGURES\n'+TEXT])[0]['items'][0])

    def test_priority_is_not_a_prior_period(self):
        raw = b'Invoice,Currency,Service,Amount,Invoice total,Due\nA,USD,Priority support,15,15,15'
        self.assertEqual(review([raw])[0]['due'],'15')
        for label in (b'Prior support',b'Prior period',b'Priority payment',b'Priority prior invoice',
                      b'PriorCharge',b'Priority credit',b'Priority adjustment'):
            v = review([raw.replace(b'Priority support',label)])[0]
            self.assertFalse(v['trust']['checkedBalance'],label)
