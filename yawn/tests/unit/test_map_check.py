"""Only original, complete and mutually consistent facts can reach analysis."""
import json
from unittest import TestCase

from evidence.charges import Invalid
from evidence.map_check import verify
from evidence.tables import Numeric


SCOPE = [('invoice', 'Canary-7'), ('currency', 'USD')]
ITEM = ('item', '100', 'Canary hosting')
TOTAL = ('total', '100')
DUE = ('due', '100')
MATCH = ('receipt', '25', 'Canary receipt 1', 'Canary-7')
OTHER = ('receipt', '25', 'Canary receipt 2', 'Canary-8')


def transcript(entries):
    return [[role, f'Sheet 2 · B{i}', value, *extra, *['']*(2-len(extra))]
            for i, (role, value, *extra) in enumerate(entries, 1)]


def check(*entries, **kwargs):
    return verify(transcript([*SCOPE, *entries]), 'dot', False, **kwargs)


class MappingSettlement(TestCase):
    def test_exact_allocation_once_and_safe_provenance(self):
        view = check(ITEM, ('item','50','Canary backup'), ('credit','10','Credit applied'),
                     ('tax','2'), ('subtotal','150'), ('total','142'), ('opening','-5'),
                     MATCH, OTHER, ('paid','25'), ('closing','112'), ('dispute','Canary note'),
                     ('account','Canary-4'), ('period','2026-04'))
        self.assertNotIn('Canary', json.dumps(view))
        self.assertEqual((view['total'], view['due']), ('142','112'))
        self.assertEqual(view['driver']['source'], 'Sheet 2 · B3')
        self.assertEqual([row['amount'] for row in view['bridge']],
                         ['USD 142.00', 'USD −5.00', 'USD −25.00', 'USD 112.00'])
        self.assertTrue(any('Sheet 2 · B11' in s and 'Excluded' in s for s in view['items'][0]['notes']))
        facts = {f['role']: f for f in view['evidence']['facts']}
        self.assertEqual(facts['credit']['amount'], '-10')
        self.assertEqual(facts['service subtotal']['amount'], '150')
        self.assertEqual(facts['payments']['source'], 'Sheet 2 · B12')
        claims = {a['path']:a['amount'] for a in view['assertions']}
        self.assertEqual(claims['/bridge/2/amount'], '-25')
        self.assertEqual(claims['/driver/amount'], '100')
        self.assertEqual(view['trust']['dispute'], 'disputed')
        self.assertEqual(view['trust']['facts']['period'], 'reported')
        self.assertTrue(view['trust']['checkedBalance'])
        self.assertFalse(view['trust']['paymentAuthorized'])

    def test_receipt_can_be_the_payment_evidence(self):
        for history, due in (([], '75'), ([('opening','10')], '85')):
            v = check(ITEM, TOTAL, OTHER, MATCH, *history, ('due',due))
            self.assertEqual(v['normalized']['payment'], '25')
            self.assertEqual(v['invoice_only'], not history)
            self.assertEqual(v['trust']['dispute'], 'not_disclosed')
            self.assertEqual(v['trust']['state'], 'verified')

    def test_foreign_or_unallocated_or_duplicate_receipts_stop(self):
        for receipts in ([OTHER], [MATCH,MATCH], [MATCH,(*OTHER[:3], '')],
                         [MATCH,(*OTHER[:3],'Canary7')], [MATCH,(*OTHER[:3],'canary-7')], [MATCH,(*OTHER[:3],'unknown')],
                         [MATCH, ('receipt','-25',*OTHER[2:])], [MATCH, ('invoice_paid','24')],
                         [MATCH, ('paid','24')]):
            with self.subTest(receipts=receipts):
                with self.assertRaises(Invalid) as exc:
                    check(ITEM, TOTAL, *receipts, ('due','75'))
                self.assertNotIn('Canary', str(exc.exception))

    def test_charges_alone_never_authorize_a_balance(self):
        v = verify(transcript([*SCOPE, ITEM, TOTAL]), 'dot', True)
        self.assertTrue(v['ready'] and v['trust']['checkedCharges'] and v['trust']['reviewable'])
        self.assertFalse(v['trust']['checkedBalance'])
        self.assertEqual(v['trust']['state'], 'partial')
        self.assertEqual(v['checkedItemSum'], v['total'])
        self.assertEqual(v['trust']['dispute'], 'disputed')
        self.assertNotIn('due', v)

    def test_no_invoice_total_requires_independent_subtotal_and_payable(self):
        v = check(ITEM, ('subtotal','100'), ('credit','-5','Credit'), ('tax','10'),
                  ('invoice_paid','20'), ('due','85'))
        self.assertEqual(v['total'], '100')
        self.assertEqual(v['bridge'][0]['label'],'Service subtotal')
        self.assertEqual([r['amount'] for r in v['bridge']],
                         ['USD 100.00','USD 10.00','USD −5.00','USD −20.00','USD 85.00'])
        facts = {f['role']:f for f in v['evidence']['facts']}
        self.assertEqual(facts['service subtotal']['amount'], '100')
        self.assertEqual(facts['invoice']['status'], 'calculated')
        self.assertEqual(facts['invoice']['amount'],'105')
        for controls in ([DUE], [('subtotal','100')], [('subtotal','99'), DUE],
                         [('subtotal','100'), ('opening','0'), ('paid','0'), DUE],
                         [('subtotal','100'), ('tax','5'), DUE]):
            with self.subTest(controls=controls), self.assertRaises(Invalid):
                check(ITEM, *controls)

    def test_unexplained_activity_and_inconsistent_controls_stop(self):
        for fields in ([('paid','0'),DUE], [('closing','100')], [('opening','0'),DUE],
                       [TOTAL,DUE], [DUE,DUE], [DUE,('closing','100')], [MATCH],
                       [('invoice_paid','0'), ('opening','0'), DUE], [('due','99')],
                       [('paid','2'),('opening','3'),DUE], [('unknown','0','Canary note')],
                       [('currency','EUR')], [('invoice','Canary-8')], [('period','2026-13')],
                       [('tax','-2'),('item','2','Storage')], [('credit','1','Credit'), ('tax','1')],
                       [('credit','5','Credit applied'),('credit','-5','Credit'),('tax','10')]):
            with self.subTest(fields=fields), self.assertRaises(Invalid):
                check(ITEM, TOTAL, *fields)

    def test_reversal_discount_negative_balance_and_signs(self):
        for discount in ('9','-9'):
            view = check(ITEM, ('item','5','Credit reversal'), ('discount',discount,'Discount'),
                         ('total','96'), ('invoice_paid','120'), ('due','-24'))
            self.assertEqual(view['due'], '-24')
            self.assertEqual(view['driver']['amount'], 'USD 100.00')
        with self.assertRaises(Invalid):
            check(ITEM, ('item','-5','Credit reversal'), ('total','95'))
        with self.assertRaises(Invalid):
            check(ITEM, ('credit','-5','Credit reversal'), ('total','95'))

    def test_zero_id_and_repeated_amounts(self):
        v = check((*ITEM,'0'), (*ITEM,'1'), ('total','200'), ('due','200'))
        self.assertTrue(v['trust']['checkedBalance'])
        for pair in ((ITEM, ITEM), ((*ITEM,'X1'), (*ITEM,'x1')), ((*ITEM,'0'), ITEM)):
            with self.assertRaises(Invalid):
                check(*pair, ('total','200'))

    def test_exact_decimal_convention_and_typed_amounts(self):
        rows = transcript([*SCOPE, ('item','1,200','Compute'), ('item',Numeric('0.000000000001'),'Backup'),
                           ('total','1,200000000001'), ('due','1,200000000001')])
        v = verify(rows, 'comma', False, confirmed_scale=True)
        self.assertEqual(v['due'], '1.200000000001')
        self.assertEqual(v['evidence']['confirmations'], ['decimal convention'])
        with self.assertRaises(Invalid):
            verify(rows, 'dot', False)

    def test_invalid_tokens_and_misclassified_controls_stop(self):
        for raw in ('', 'USD 10,00', '1e2', '100.0000000000001', '+100', '−100', 'NaN', None):
            with self.subTest(raw=raw), self.assertRaises(Invalid):
                check(('item',raw,'Compute'), TOTAL, DUE)
        for label in ('Invoice total', 'Pending payment', 'Sales tax', 'Credit', 'Previous balance'):
            with self.assertRaises(Invalid):
                check(('item','100',label), TOTAL, DUE)

    def test_failed_checks_show_only_safe_coordinates(self):
        for loc in ('Sheet 1 · A1', 'Canary', 'Sheet 2 · B1'):
            rows = transcript([*SCOPE, ITEM, ('total','12345.67')])
            rows[-1][1] = loc
            with self.assertRaises(Invalid) as exc:
                verify(rows, 'dot', False)
            self.assertNotIn('Canary', str(exc.exception))
            self.assertNotIn('12,345', str(exc.exception))
            self.assertNotIn('USD', str(exc.exception))
