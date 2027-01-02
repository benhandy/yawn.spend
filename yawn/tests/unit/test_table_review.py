"""Exercise visual decisions through the same entry point as Workspace."""
from base64 import b64encode
import unittest

from opportunities.onboard import preview


def view(raw, model=None, move=None):
    request=dict(files=[b64encode(raw).decode()],bindings={})
    if model:
        request['mapping'] = dict(stamp=model['stamp'],path=model.get('path',[]))
        if move is not None:
            request['mapping']['move'] = move
    return preview(None,request)


def open_table(raw):
    v=view(raw)
    m=view(raw,v['mapOffer'])['mapping']
    assert m['stage']=='table'
    return m


BILL=b'Invoice number,AX-69\nCurrency,USD\nActivity,Metered spend\nCompute,12\nStorage,3\nInvoice total,15\nAmount due,15\n'


class VisualReview(unittest.TestCase):
    def test_private_until_opened_and_replayed(self):
        self.assertNotIn('AX-69',str(view(BILL)))
        m=open_table(BILL)
        self.assertEqual(m['tables'][0]['locations'][1][1],'Record 5 · B · line 5')
        self.assertEqual(m['tables'][0]['records'][1],['Storage','3'])
        v=view(BILL,m,[0])
        self.assertTrue(v['trust']['checkedBalance'])
        self.assertEqual(v['due'],'15')
        self.assertIn('service amount column',v['evidence']['confirmations'])
        self.assertEqual(v,view(BILL,v['mapping']))
        self.assertFalse(v['trust']['paymentAuthorized'])

    def test_coverage_and_bounds(self):
        m=open_table(BILL)
        for selection in ([0,0,0],[0,1,1]):
            v=view(BILL,m,selection)
            self.assertFalse(v['trust']['checkedCharges'])
            self.assertEqual(v['mapping']['stage'],'hold')
        for bad in ([],[0,0,2],[0,1,0],[1],[True],['0'],[0,1],[0,-1,0]):
            with self.assertRaises(ValueError):
                view(BILL,m,bad)
        for changed in (BILL+b'\n',BILL.replace(b'AX-69',b'AX-89'),BILL.replace(b'USD',b'GBP')):
            with self.assertRaises(ValueError):
                view(changed,m,[0])

    def test_qualifiers_and_unaccounted_values(self):
        for heading in ('Yearly budget','Unapplied debit','Cost per seat','Unit price','Usage units',
                        'Invoice total','Count','List price','Estimated spend','Billed credits','VAT charge'):
            raw=BILL.replace(b'Metered spend',heading.encode())
            self.assertNotIn('mapOffer',view(raw),heading)
        for suffix in (b'Unknown fee,2',b'Invoice total,15',b'Invoice number,AX-91',b'Currency,GBP'):
            raw=BILL+suffix
            if 'mapOffer' in view(raw):
                v=view(raw,open_table(raw),[0])
                self.assertFalse(v['trust']['checkedCharges'])

    def test_prices_must_extend(self):
        raw=BILL.replace(b'Activity,',b'Activity,Units,Unit price,').replace(b'Compute,',b'Compute,2,6,').replace(
            b'Storage,',b'Storage,1,3,').replace(b',15',b',,,15')
        self.assertTrue(view(raw,open_table(raw),[0])['trust']['checkedBalance'])
        altered=raw.replace(b',2,6,',b',2,7,')
        self.assertFalse(view(altered,open_table(altered),[0])['trust']['checkedCharges'])

    def test_structure_without_semantics_never_reaches_the_ledger(self):
        raw = b'Invoice number,AX-69\nCurrency,USD\nPlan,Units,Average,Last\nInference,2,15,15\nStorage,1,10,10\nInvoice total,25\nAmount due,25'
        v=view(raw)
        self.assertNotIn('mapOffer',v)
        self.assertNotIn('AX-69',str(v))
        m=view(raw,v['inspectOffer'])['mapping']
        self.assertEqual(m['tables'][0]['options'],[])
        self.assertEqual(m['tables'][0]['records'][1],['Storage','1','10','10'])
        self.assertIn(['Record 6 · B · line 6','25'],[list(row) for row in m['context']])
        with self.assertRaises(ValueError):
            view(raw,m,[0])

    def test_customer_must_confirm_a_native_schedule_and_caption(self):
        raw=b'Forest Hosting\nINVOICE\nInvoice number: S-112\nCurrency: GBP\nLine items\nHosting: 16.25\nStorage: 7.75\nInvoice total: 24.00\nAmount due: 24.00'
        m=open_table(raw)
        self.assertEqual(m['tables'][0]['caption'],'Forest Hosting')
        result=view(raw,m,[0])
        self.assertIn('unlabelled title',result['evidence']['confirmations'])
        self.assertNotIn('issuer',result['evidence']['locations'])
        for unsafe in (b'Debt Forgiven',b'Sample Invoice',b'In Hundreds',b'Canadian Dollars'):
            bad=raw.replace(b'Forest Hosting',unsafe)
            if 'mapOffer' in view(bad):
                self.assertEqual(view(bad,view(bad)['mapOffer'])['mapping']['stage'],'hold')

    def test_currency_markers_and_parentheses(self):
        raw=BILL.replace(b'USD',b'CAD').replace(b',12',b',C$12').replace(b',3',b',CAD 3').replace(
            b'Invoice total,15',b'Account credit,(C$1)\nInvoice total,CA$14').replace(b'Amount due,15',b'Amount due,14')
        v=view(raw,open_table(raw),[0])
        self.assertEqual(v['due'],'14')
        self.assertIn('(C$1)',str(v['mapping']['rows']))
        for bad in (b'(A$1)',b'(C$1',b'(-C$1)',b'USD 1',b'-$-1',b'(C$1))'):
            bill=raw.replace(b'(C$1)',bad)
            result=view(bill)
            if 'mapOffer' in result:
                result=view(bill,open_table(bill),[0])
            self.assertFalse(result['trust']['checkedBalance'])

    def test_qualifications_block_even_balanced_tables(self):
        for raw in [title+b'\n'+BILL for title in (b'Implied Decimals',b'Projected Spend',b'What If',b'Budget Forecast',
                       b'Budgeted Cloud Services',b'Gratis Cloud Services',b'Hypothetical Data')] + [
            BILL.replace(b'Storage',s) for s in (b'Unbillable',b'Invalid Charge',b'Charge Declined',b'Held Charge',b'Gratis Storage')]:
            v=view(raw)
            if 'mapOffer' in v:
                m=open_table(raw)
                if m['stage']!='hold':
                    v=view(raw,m,[0])
            self.assertFalse(v['trust']['checkedCharges'],raw)

    def test_credit_sign_on_either_side_of_symbol(self):
        for token in (b'$-1',b'$ -1',b'-$1',b'($1)'):
            raw=BILL.replace(b'Invoice total,15',b'Credit,'+token+b'\nInvoice total,14').replace(b'Amount due,15',b'Amount due,14')
            self.assertEqual(view(raw,open_table(raw),[0])['due'],'14')

    def test_dispute_follows_the_original_and_regional_readings(self):
        by_line = BILL.replace(b'Activity,',b'Dispute,Activity,').replace(
            b'Compute,',b'Yes,Compute,').replace(b'Storage,',b'No,Storage,')
        for raw in (by_line, BILL+b'Dispute flag,yes\n'):
            self.assertTrue(view(raw)['mapOffer']['disputed'])
            m=open_table(raw)
            self.assertTrue(m['disputed'])
            v=view(raw,m,[0])
            self.assertTrue(v['mapping']['disputed'])
            self.assertEqual(v['trust']['dispute'],'disputed')
            self.assertFalse(v['trust']['paymentAuthorized'])
