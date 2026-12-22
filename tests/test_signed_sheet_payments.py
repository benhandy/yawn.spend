"""Check signed payment evidence through the Workspace request boundary."""
import unittest

from test_invoice_recovery import request


BILL = b"""Invoice number,FJ-86
Currency,EUR

Harbor Branch
Service,Line amount
Model inference,"65,20"

Upland Branch
Service,Line amount
Embeddings,"35,30"

Invoice Summary
Invoice total,"100,50"
Receipt Reference,RC-16
Payment received,"(30,25)"
Amount due,"70,25"
"""

REGISTER = b"""Receipt Reference\tInvoice Reference\tCurrency\tApplied Amount\tAllocation Status
RC-17\tFJ-89\tEUR\t30.25\tPosted
RC-16\tFJ-86\tEUR\t30.25\tApplied
"""


def review(invoice):
    out = request(invoice)
    offer = out.get('inspectOffer') or out.get('mapOffer')
    if offer is None:
        return out
    out = request(invoice, offer)
    while out['mapping']['stage'] == 'progress':
        out = request(invoice, out, move=[out['mapping']['question']['id'], 0])
    while out['mapping']['stage'] == 'teach' and out['mapping']['lesson']['role'] != 'payment':
        out = request(invoice, out, move=[0])
    return out


class SignedSheetPayments(unittest.TestCase):
    def test_exact_reference_and_separate_decimal_formats(self):
        for heading, amount in ((b'Receipt Reference', b'(30,25)'), (b'Payment Ref', b'-30,25'),
                                (b'Remittance Ref', b'(30,25)')):
            with self.subTest(heading=heading, amount=amount):
                invoice = BILL.replace(b'Receipt Reference', heading).replace(b'(30,25)', amount)
                lesson = review(invoice)
                evidence = lesson['mapping']['remittance']
                self.assertTrue(evidence['enter'])
                self.assertEqual(evidence['invoice']['receipt'], 'RC-16')
                self.assertTrue(lesson['mapping']['lesson']['deduction'])
                self.assertEqual(evidence['invoice']['amount'], amount.decode())
                self.assertFalse(lesson['trust']['checkedBalance'])

                proposal = request(invoice, lesson, move=[2], proof=REGISTER)
                evidence = proposal['mapping']['remittance']
                self.assertEqual(evidence['status'], 'match')
                self.assertEqual(evidence['candidate']['receipt'], 'RC-16')
                self.assertEqual(evidence['candidate']['amount'], '30.25')
                self.assertNotEqual(evidence['invoice']['amountSource'], evidence['candidate']['amountSource'])
                self.assertFalse(proposal['trust']['checkedBalance'])

                confirmed = request(invoice, proposal, proof=REGISTER, match=evidence['token'])
                self.assertTrue(confirmed['trust']['checkedBalance'])
                self.assertFalse(confirmed['trust']['paymentAuthorized'])
                self.assertEqual(confirmed['normalized']['payment'], '30.25')
                self.assertEqual(confirmed['due'], '70.25')
                self.assertEqual([row[2] for row in confirmed['mapping']['rows'] if row[0] == 'paid'],
                                 [amount.decode()])
                removed = request(invoice, confirmed)
                self.assertFalse(removed['trust']['checkedBalance'])
                self.assertEqual(removed['mapping']['remittance']['status'], 'needed')
                self.assertEqual(removed['mapping']['taught'], confirmed['mapping']['taught'])

    def test_inline_reference_preserves_exact_identifier(self):
        invoice = BILL.replace(b'Receipt Reference,RC-16', b'Receipt ID: RC-16')
        lesson = review(invoice)
        evidence = lesson['mapping']['remittance']['invoice']
        self.assertEqual(evidence['receipt'], 'RC-16')
        original = [row['value'] for row in lesson['mapping']['coverage']
                    if row['source'] == evidence['receiptSource']]
        self.assertEqual(original, ['Receipt ID: RC-16'])
        proposal = request(invoice, lesson, move=[2], proof=REGISTER)
        self.assertEqual(proposal['mapping']['remittance']['status'], 'match')

    def test_new_signed_reference_requires_evidence_and_verifies_the_printed_balance(self):
        invoice = BILL.replace(b'70,25', b'70,26')
        lesson = review(invoice)
        self.assertTrue(lesson['mapping']['remittance']['required'])
        with self.assertRaises(ValueError):
            request(invoice, lesson, move=[0])

        proposal = request(invoice, lesson, move=[2], proof=REGISTER)
        out = request(invoice, proposal, proof=REGISTER, match=proposal['mapping']['remittance']['token'])
        self.assertFalse(out['trust']['checkedBalance'])
        self.assertIn('does not add up', out['mapping']['reason'])

    def test_incorrect_or_inactive_allocations_stay_held(self):
        lesson = review(BILL)
        for old, new, reason in (
            (b'RC-16', b'RC-18', 'receipt reference differs'),
            (b'RC-16', b'RC16', 'reference conflicts'),
            (b'FJ-86', b'FJ-89', 'reference conflicts'),
            (b'FJ-86\tEUR', b'FJ-86\tUSD', 'currency differs'),
            (b'\tApplied\n', b'\tPending\n', 'marked pending'),
            (b'\tApplied\n', b'\tReversed\n', 'marked reversed'),
            (b'\tApplied\n', b'\tRefunded\n', 'marked as a refund'),
            (b'\tApplied\n', b'\tNot Applied\n', 'active allocation'),
            (b'Applied Amount', b'Receipt Amount', 'explicitly applied'),
            (b'30.25\tApplied', b'29.25\tApplied', 'amount differs'),
            (b'30.25\tApplied', b'-30.25\tApplied', 'positive applied amount'),
            (b'30.25\tApplied', b'(30.25)\tApplied', 'positive applied amount'),
        ):
            with self.subTest(new=new):
                out = request(BILL, lesson, move=[2], proof=REGISTER.replace(old, new))
                self.assertFalse(out['trust']['checkedBalance'])
                evidence = out['mapping']['remittance']
                self.assertEqual(evidence['status'], 'held')
                self.assertIn(reason, evidence['detail'])
                self.assertNotIn('token', evidence)

    def test_invoice_locale_cannot_resolve_register_ambiguity(self):
        invoice = BILL.replace(b'EUR', b'BHD').replace(b'(30,25)', b'-30').replace(b'70,25', b'70,50')
        register = REGISTER.replace(b'EUR', b'BHD').replace(b'30.25', b'30.000')
        lesson = review(invoice)
        out = request(invoice, lesson, move=[2], proof=register)
        self.assertEqual(out['mapping']['remittance']['status'], 'held')
        self.assertIn('format is ambiguous', out['mapping']['remittance']['detail'])
        self.assertFalse(out['trust']['checkedBalance'])

        # The unrelated row can establish how the register itself prints decimals.
        register = register.replace(b'30.000\tPosted', b'30.25\tPosted')
        out = request(invoice, out, proof=register)
        self.assertEqual(out['mapping']['remittance']['status'], 'match')

    def test_inactive_invoice_postings_cannot_enter_the_allocation_review(self):
        for label, detail in ((b'Payment pending', 'pending'), (b'Payment reversed', 'reversal'),
                              (b'Payment received (refunded)', 'refund')):
            with self.subTest(label=label):
                invoice = BILL.replace(b'Payment received', label)
                out = review(invoice)
                self.assertFalse(out['trust']['checkedBalance'])
                model = out.get('mapping', {})
                self.assertNotIn('remittance', model)
                self.assertIn(detail, model.get('reason') or out['warnings'][0]['message'])

    def test_multiple_possible_allocations_cannot_choose_by_amount(self):
        lesson = review(BILL)
        register = REGISTER.replace(b'FJ-89\tEUR\t30.25', b'FJ-86\tEUR\t1.00')
        out = request(BILL, lesson, move=[2], proof=register)
        self.assertFalse(out['trust']['checkedBalance'])
        self.assertIn('Several remittance rows', out['mapping']['remittance']['detail'])
