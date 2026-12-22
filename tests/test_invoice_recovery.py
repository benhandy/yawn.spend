"""Exercise row meanings and detached proof through Workspace's request boundary."""
import base64
import unittest

from opportunities.onboard import preview
from test_progressive import xml_rows
from test_tables import workbook


BILL = b"""Invoice number,FJ-80
Currency,USD

Harbor Branch
Service,Line amount
Model inference,65

Upland Branch
Service,Line amount
Embeddings,35

Invoice Summary
Tax on this invoice,5
Invoice total,105
Payment applied,30
Amount due,75
"""

REGISTER = b"""Receipt ID,Invoice Number,Currency,Applied Amount,Payment Status
R-10,FJ-81,USD,30,Posted
R-11,FJ-80,USD,30,Posted
"""


def request(raw, current=None, move=None, proof=None, match=None):
    payload = dict(files=[base64.b64encode(raw).decode()], bindings={})
    if current is not None:
        model = current.get('mapping', current)
        payload['mapping'] = dict(path=model.get('path', []), stamp=model['stamp'])
        if move is not None:
            payload['mapping']['move'] = move
        if match is not None:
            payload['mapping']['match'] = match
    if proof is not None:
        payload['remittance'] = base64.b64encode(proof).decode()
    return preview(None, payload)


def begin(raw):
    out = request(raw)
    return request(raw, out.get('inspectOffer') or out['mapOffer'])


def choose_row(raw=BILL):
    out = begin(raw)
    while out['mapping']['stage'] == 'progress' and not out['mapping']['question'].get('recovery'):
        out = request(raw, out, move=[out['mapping']['question']['id'], 0])
    return out


def attach(raw=BILL, proof=REGISTER):
    entry = choose_row(raw)
    if entry['mapping']['stage'] == 'progress':
        entry = request(raw, entry, move=[entry['mapping']['question']['id'], 0])
    return request(raw, entry, proof=proof)


class InvoiceEvidenceRecovery(unittest.TestCase):
    def test_first_eligible_row_is_printed_and_reversible(self):
        row = choose_row()
        question = row['mapping']['question']
        self.assertEqual(question['role'], 'tax')
        self.assertEqual(question['label'], 'Tax on this invoice')
        self.assertEqual(question['value'], '5')
        self.assertIn('Record 13', question['valueSource'])
        self.assertIn('Invoice Summary', [entry['value'] for entry in question['nearby']])
        self.assertFalse(row['trust']['checkedBalance'])
        before = row['mapping']['taught']
        hold = request(BILL, row, move=[question['id'], -1])
        self.assertFalse(hold['ready'])
        self.assertIn('how its sign affects this invoice', hold['mapping']['reason'])
        edit = request(BILL, hold, move=[-1, question['id']])
        resumed = request(BILL, edit, move=[question['id'], 0])
        self.assertEqual(resumed['mapping']['taught'][:len(before)], before)
        self.assertEqual(resumed['mapping']['remittance']['status'], 'needed')

    def test_invalid_role_or_material_row_stays_on_hold(self):
        for label in (b'Tax estimate on this invoice', b'Tax on another invoice', b'Unused tax on this invoice',
                      b'Rounding suspense', b'Tax on this invoice (reversed)'):
            with self.subTest(label=label):
                held = choose_row(BILL.replace(b'Tax on this invoice', label))
                self.assertTrue(not held['trust']['checkedBalance'] and not held['ready'])
                self.assertNotIn('remittance', held['mapping'])

    def test_receipt_corroborates_once_and_requires_confirmation(self):
        proposal = attach()
        m = proposal['mapping']
        self.assertFalse(proposal['ready'])
        evidence = m['remittance']
        self.assertEqual(evidence['status'], 'match')
        self.assertEqual(evidence['candidate']['receipt'], 'R-11')
        self.assertEqual(evidence['candidate']['reference'], 'FJ-80')
        self.assertEqual(len(evidence['records']), 2)
        out = request(BILL, proposal, proof=REGISTER, match=evidence['token'])
        self.assertTrue(out['trust']['checkedBalance'])
        self.assertFalse(out['trust']['paymentAuthorized'])
        self.assertEqual((out['normalized']['tax'], out['normalized']['payment'], out['due']), ('5','30','75'))
        self.assertEqual(out['mapping']['beforePayment'], 'USD 105.00')
        self.assertIn('Remittance · Record 3', out['evidence']['locations']['applied remittance'])
        self.assertEqual(out, request(BILL, out, proof=REGISTER, match=out['mapping']['match']))

    def test_remove_replace_and_edit_withdraw_result(self):
        proposal = attach()
        token = proposal['mapping']['remittance']['token']
        verified = request(BILL, proposal, proof=REGISTER, match=token)
        answers = verified['mapping']['taught']
        for proof, status in ((None, 'needed'), (REGISTER.replace(b'R-11', b'R-71'), 'match'),
                              (REGISTER.replace(b'Posted', b'Pending'), 'held')):
            with self.subTest(status=status):
                current = request(BILL, verified, proof=proof, match=token)
                self.assertFalse(current['trust']['checkedBalance'])
                self.assertEqual(current['mapping']['remittance']['status'], status)
                self.assertEqual(current['mapping']['taught'], answers)
        edit = request(BILL, verified, move=[-1, answers[-1]['id']], proof=REGISTER)
        self.assertFalse(edit['ready'])
        held = request(BILL, edit, move=[answers[-1]['id'], -1], proof=REGISTER)
        self.assertFalse(held['ready'])
        self.assertEqual(held['mapping']['taught'][:-1], answers[:-1])

    def test_bad_remittance_and_bad_balance_stay_held(self):
        for proof in (
            REGISTER.replace(b'R-11,FJ-80', b'R-11,FJ-88'),
            REGISTER.replace(b'R-11,FJ-80,USD', b'R-11,FJ-80,CAD'),
            REGISTER.replace(b'R-11,FJ-80,USD,30', b'R-11,FJ-80,USD,29'),
            REGISTER.replace(b'R-11', b'R-10'),
            REGISTER + b'R-11,FJ-88,USD,20,Applied\n',
            REGISTER.replace(b'Posted', b'Reversed'),
            REGISTER + REGISTER,
        ):
            with self.subTest(proof=proof):
                hold = attach(proof=proof)
                self.assertFalse(hold['ready'])
                self.assertEqual(hold['mapping']['remittance']['status'], 'held')
        bad = BILL.replace(b'Amount due,75', b'Amount due,76')
        proposal = attach(raw=bad)
        out = request(bad, proposal, proof=REGISTER, match=proposal['mapping']['remittance']['token'])
        self.assertFalse(out['trust']['checkedBalance'])
        self.assertIn('does not add up', out['mapping']['reason'])

    def test_canonical_schedule_can_attach_in_existing_review(self):
        raw = b'Invoice number,FJ-80\nCurrency,USD\nDescription,Amount\nCompute,100\nInvoice total,100\nPayment applied,30\nAmount due,70'
        entry = begin(raw)
        self.assertEqual(entry['mapping']['stage'], 'charges')
        selected = request(raw, entry, move=[entry['mapping']['first']] * 2)
        self.assertEqual(selected['mapping']['remittance']['status'], 'needed')
        proposed = request(raw, selected, proof=REGISTER)
        result = request(raw, proposed, proof=REGISTER, match=proposed['mapping']['remittance']['token'])
        self.assertEqual(result['due'], '70')

    def test_attachment_must_agree_with_printed_receipt_reference(self):
        raw = BILL.replace(b'Payment applied,30', b'Receipt ID,R-99\nPayment applied,30')
        row = choose_row(raw)
        lesson = request(raw, row, move=[row['mapping']['question']['id'], 0])
        self.assertEqual(lesson['mapping']['lesson']['role'], 'payment')
        self.assertTrue(lesson['mapping']['remittance']['enter'])
        self.assertEqual(lesson['mapping']['remittance']['invoice']['receipt'], 'R-99')
        wrong = request(raw, lesson, move=[2], proof=REGISTER)
        self.assertFalse(wrong['ready'])
        self.assertIn('differs', wrong['mapping']['reason'])
        proof = REGISTER.replace(b'R-11', b'R-99')
        proposal = request(raw, wrong, proof=proof)
        verified = request(raw, proposal, proof=proof, match=proposal['mapping']['remittance']['token'])
        self.assertEqual(verified['due'], '75')
        removed = request(raw, verified)
        self.assertEqual(removed['mapping']['remittance']['status'], 'needed')
        self.assertFalse(removed['ready'])

    def test_detached_remittance_cannot_bind_unscoped_worksheet(self):
        charges = b'Invoice number,FJ-80\nCurrency,USD\nService,Line amount\nCompute,100\nInvoice total,100'
        summary = b'Payment applied,30\nReceipt ID,R-11\nAmount due,70'
        raw = workbook(xml_rows(summary), extra={
            'xl/worksheets/sheet2.xml': f'<worksheet><sheetData>{xml_rows(charges)}</sheetData></worksheet>'
        })
        out = begin(raw)
        while out['mapping']['stage'] == 'teach' and not out['mapping'].get('remittance', {}).get('enter'):
            out = request(raw, out, move=[0])
        self.assertTrue(out['mapping']['remittance']['enter'])
        held = request(raw, out, move=[2], proof=REGISTER)
        self.assertFalse(held['trust']['checkedBalance'])
        self.assertIn('single invoice sheet', held['mapping']['reason'])

    def test_recovered_credit_preserves_the_printed_sign(self):
        for credit in (b'5', b'-5'):
            raw = (BILL.replace(b'Tax on this invoice,5', b'Credit applied to this invoice,'+credit)
                   .replace(b'Invoice total,105', b'Invoice total,95')
                   .replace(b'Amount due,75', b'Amount due,65'))
            proposal = attach(raw=raw)
            self.assertEqual(proposal['mapping']['remittance']['status'], 'match')
            out = request(raw, proposal, proof=REGISTER, match=proposal['mapping']['remittance']['token'])
            self.assertEqual(out['due'], '65')
            self.assertEqual(out['normalized']['credit'], '5')

    def test_scoped_digital_transfer_charge_does_not_admit_financial_transfers(self):
        raw = BILL.replace(b'Model inference', b'Cross-region data transfer egress')
        proposal = attach(raw)
        out = request(raw, proposal, proof=REGISTER, match=proposal['mapping']['remittance']['token'])
        self.assertEqual(out['due'], '75')
        self.assertIn('Cross-region data transfer egress', str(out['mapping']['rows']))
        for qualifier in (b'Bank transfer', b'Balance transfer', b'Prior data transfer',
                          b'Data transfer in cents', b'Data transfer waived', b'Data transfer pending'):
            alternate = BILL.replace(b'Model inference', qualifier)
            with self.subTest(qualifier=qualifier):
                out = attach(alternate)
                self.assertFalse(out['ready'])
                self.assertNotIn('remittance', out['mapping'])

    def test_explicit_local_tax_credit_and_subtotal_descriptions_are_reviewable(self):
        for original, replacement, change in (
            (b'Tax on this invoice,5', b'Local tax charged,5', b''),
            (b'Tax on this invoice,5', b'Promotional credit deducted,5', b'credit'),
            (b'Tax on this invoice,5', b'Service items subtotal,100\nLocal tax charged,5', b''),
        ):
            raw = BILL.replace(original, replacement)
            if change:
                raw = raw.replace(b',105', b',95').replace(b',75', b',65')
            entry = choose_row(raw)
            while entry['mapping']['stage'] == 'progress':
                q = entry['mapping']['question']
                entry = request(raw, entry, move=[q['id'], 0])
            proposed = request(raw, entry, proof=REGISTER)
            out = request(raw, proposed, proof=REGISTER, match=proposed['mapping']['remittance']['token'])
            self.assertEqual(out['due'], '65' if change else '75')

    def test_signed_explicit_payment_is_corroborated_as_a_deduction(self):
        for token in (b'-30', b'(30)'):
            raw = BILL.replace(b'Payment applied,30', b'Payment applied,'+token)
            with self.subTest(token=token):
                proposal = attach(raw)
                self.assertEqual(proposal['mapping']['remittance']['invoice']['amount'], token.decode())
                out = request(raw, proposal, proof=REGISTER, match=proposal['mapping']['remittance']['token'])
                self.assertEqual(out['due'], '75')
                self.assertEqual(out['normalized']['payment'], '30')
                self.assertIn(token.decode(), [row[2] for row in out['mapping']['rows'] if row[0]=='paid'])
        for label in (b'Amount paid', b'Payment reversed', b'Financial transfer'):
            raw = BILL.replace(b'Payment applied,30', label+b',-30')
            with self.subTest(label=label):
                preview = request(raw)
                held = attach(raw) if preview.get('mapOffer') or preview.get('inspectOffer') else preview
                self.assertFalse(held['ready'])
                self.assertFalse(held['trust']['checkedBalance'])

    def test_proof_cannot_be_used_without_active_invoice_source(self):
        with self.assertRaises(ValueError):
            request(BILL, proof=REGISTER)
        first = choose_row()
        with self.assertRaises(ValueError):
            request(BILL.replace(b'Embeddings,35', b'Embeddings,36'), first, proof=REGISTER)
