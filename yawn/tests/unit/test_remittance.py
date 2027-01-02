"""The detached register cannot turn a plausible amount into an invoice link."""
from dataclasses import replace
import unittest

from evidence import remittance, tables


HEADER = b'Receipt ID,Invoice Reference,Currency,Applied Amount,Payment Status\n'
OTHER = b'R-10,FJ-81,USD,30,Posted\n'
MATCH = b'R-11,FJ-80,USD,30,Posted\n'
TARGET = remittance.PaymentTarget(
    invoice='FJ-80', invoice_source='Record 1 · B · line 1',
    currency='USD', currency_source='Record 2 · B · line 2',
    amount='30', amount_source='Record 13 · B · line 13', style='dot')


def proposal(rows, target=TARGET, header=HEADER):
    return remittance.detached(header + rows).propose(target)


class DetachedRemittanceTest(unittest.TestCase):
    def assertHeld(self, result, reason):
        self.assertEqual(result['status'], 'held')
        self.assertIn(reason, result['detail'])
        self.assertNotIn('candidate', result)

    def test_equal_amounts_match_by_invoice_and_keep_both_source_rows(self):
        evidence = proposal(OTHER + MATCH)
        self.assertEqual(evidence['status'], 'match')
        self.assertEqual([row['receipt'] for row in evidence['records']], ['R-10', 'R-11'])
        self.assertEqual(evidence['invoice'], TARGET.view())
        candidate = evidence['candidate']
        self.assertEqual(candidate['reference'], TARGET.invoice)
        self.assertEqual(candidate['referenceSource'], 'Record 3 · B · line 3')
        self.assertEqual(candidate['currencySource'], 'Record 3 · C · line 3')
        self.assertEqual(candidate['amountSource'], 'Record 3 · D · line 3')
        self.assertEqual(candidate['statusSource'], 'Record 3 · E · line 3')
        self.assertIs(type(candidate['checkedAmount']), tables.Numeric)
        self.assertEqual(candidate['checkedAmount'], '30')
        self.assertHeld(proposal(OTHER), 'No remittance row names this invoice')

    def test_receipt_reference_on_the_invoice_must_agree(self):
        exact = replace(TARGET, receipt='R-11', receipt_source='Record 12 · B · line 12')
        self.assertEqual(proposal(MATCH, exact)['status'], 'match')
        for reference in ('R-12', 'r-11', 'R.11'):
            with self.subTest(reference=reference):
                self.assertHeld(proposal(MATCH, replace(exact, receipt=reference)), 'receipt reference')
        self.assertHeld(proposal(MATCH.replace(b'FJ-80', b'FJ-81'), exact), 'conflicts')

    def test_approximate_invoice_reference_is_never_an_exact_link(self):
        for reference in (b'fj-80', b'FJ.80', b'FJ80'):
            with self.subTest(reference=reference):
                similar = MATCH.replace(b'FJ-80', reference).replace(b'R-11', b'R-12')
                self.assertHeld(proposal(similar), 'exact reference')
                self.assertHeld(proposal(MATCH + similar), 'exact reference')

    def test_reused_or_split_receipts_are_held_across_the_entire_register(self):
        for extra in (MATCH, MATCH.replace(b'FJ-80', b'FJ-81'),
                      MATCH.replace(b'R-11', b'r.11').replace(b'FJ-80', b'FJ-81')):
            with self.subTest(extra=extra):
                self.assertHeld(proposal(MATCH + extra), 'receipt reference repeats')
        split = b'R-11,FJ-80,USD,30,Posted\nR-11,FJ-81,USD,20,Posted\n'
        self.assertHeld(proposal(split), 'split receipt')
        self.assertHeld(proposal(MATCH + MATCH.replace(b'R-11', b'R-12')), 'Several remittance rows')
        self.assertEqual(proposal(OTHER + MATCH), proposal(OTHER + MATCH))

    def test_status_can_block_even_an_exact_positive_amount(self):
        for status in (b'Reversed', b'Chargeback', b'Failed', b'Canceled', b'Posted then reversed'):
            with self.subTest(status=status):
                self.assertHeld(proposal(MATCH.replace(b'Posted', status)), 'reversed')
        for status in (b'Pending', b'Processing', b'Scheduled', b'Awaiting bank'):
            with self.subTest(status=status):
                self.assertHeld(proposal(MATCH.replace(b'Posted', status)), 'pending')
        self.assertHeld(proposal(MATCH.replace(b'Posted', b'Unallocated')), 'active allocation')
        self.assertHeld(proposal(b'R-11,FJ-80,USD,(30),Reversed\n'), 'reversed')
        self.assertEqual(proposal(OTHER.replace(b'Posted', b'Reversed') + MATCH)['status'], 'match')

    def test_status_and_reference_cannot_make_a_gross_amount_an_allocation(self):
        generic = HEADER.replace(b'Applied Amount', b'Payment Amount')
        held = proposal(MATCH, header=generic)
        self.assertHeld(held, 'shows a receipt amount')
        self.assertEqual(held['records'][0]['amountHeading'], 'Payment Amount')
        self.assertHeld(proposal(MATCH.replace(b'Posted', b'Applied'), header=generic), 'shows a receipt amount')
        explicit = generic.replace(b'Invoice Reference', b'Applied to Invoice')
        self.assertHeld(proposal(MATCH, header=explicit), 'shows a receipt amount')
        self.assertEqual(proposal(MATCH, header=HEADER.replace(b'Invoice Reference', b'Applied to Invoice'))['status'],
                         'match')
        no_status_header = HEADER.replace(b',Payment Status', b'')
        no_status_row = MATCH.replace(b',Posted', b'')
        result = proposal(no_status_row, header=no_status_header)
        self.assertEqual(result['status'], 'match')
        self.assertEqual(result['candidate']['statusSource'], '')

    def test_currency_missing_reference_and_amount_conflicts_hold(self):
        cases = (
            (MATCH.replace(b'USD', b'EUR'), 'remittance currency differs'),
            (MATCH.replace(b'USD', b''), 'supported currency code'),
            (MATCH.replace(b'FJ-80', b''), 'exact invoice reference'),
            (MATCH.replace(b'R-11', b''), 'exact receipt reference'),
            (MATCH.replace(b',30,', b',31,'), 'applied amount differs'),
            (MATCH.replace(b',30,', b',0,'), 'payment sign'),
            (MATCH.replace(b',30,', b',-30,'), 'payment sign'),
        )
        for row, reason in cases:
            with self.subTest(row=row):
                self.assertHeld(proposal(row), reason)
        self.assertHeld(proposal(MATCH, replace(TARGET, amount='-30')), 'payment sign')

    def test_register_decimal_format_is_independent_of_invoice_style(self):
        raw = b'Remittance advice\n\nReceipt ID\tInvoice Number\tCurrency\tApplied Amount\tStatus\nR-11\tFJ-80\tUSD\t30,50\tPaid\n'
        result = remittance.detached(raw).propose(replace(TARGET, amount='30.50'))
        self.assertEqual(result['candidate']['checkedAmount'], '30.5')
        self.assertEqual(result['candidate']['amount'], '30,50')
        self.assertEqual(result['candidate']['amountSource'], 'Record 4 · D · line 4')
        result = proposal(MATCH.replace(b',30,', b',30.50,'), replace(TARGET, amount='30,50', style='comma'))
        self.assertEqual(result['candidate']['checkedAmount'], '30.5')

    def test_invoice_amount_cannot_disambiguate_a_register_number(self):
        ambiguous = b'R-11,FJ-80,KWD,"1,234",Posted\n'
        target = replace(TARGET, currency='KWD', amount='1.234')
        self.assertHeld(proposal(ambiguous, target), 'format is ambiguous')
        self.assertHeld(proposal(ambiguous, replace(target, amount='1234')), 'format is ambiguous')
        result = proposal(ambiguous + b'R-12,FJ-81,KWD,"3,2",Posted\n', target)
        self.assertEqual(result['candidate']['checkedAmount'], '1.234')

    def test_unaccounted_rows_and_columns_cannot_be_skipped(self):
        self.assertHeld(proposal(MATCH + b'Total,,,30'), 'receipt reference')
        for raw in (
            HEADER + MATCH + b'R-12,FJ-81,USD,30,Posted,Refunded\n',
            HEADER.rstrip(b'\n') + b',Notes\n' + MATCH,
            HEADER.replace(b'Applied Amount', b'Applied Amount in cents') + MATCH,
            HEADER + MATCH + b'R-12,FJ-81,USD,30,=1+1\n',
            HEADER + MATCH + b'R-12,FJ-81,USD,30,"Posted\n',
        ):
            with self.subTest(raw=raw), self.assertRaises(tables.Invalid):
                remittance.detached(raw)

    def test_format_and_size_boundary(self):
        for raw in (
            b'PK\x03\x04',
            b'{"rows": []}',
            b'\xff' + HEADER + MATCH,
            (HEADER + MATCH).replace(b',', b';'),
            HEADER + MATCH * 201,
            HEADER + b' ' * remittance.MAX_DETACHED_BYTES,
        ):
            with self.subTest(raw=raw[:100]), self.assertRaises(tables.Invalid):
                remittance.detached(raw)
