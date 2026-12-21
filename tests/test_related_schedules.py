"""Ownership checks for invoice sub-schedules and external references."""
import json
from unittest import TestCase

from benchmark.workbook import workbook
from evidence.ordinary import review


COVER = ('Supplier,PrivateWork\nBill to,PrivateClient\nInvoice number,A5\nCurrency,GBP\n'
         'Dispute status,Disputed\n')
TERMS = 'Charges subtotal,20\nTax,3\nCredits applied,1\nAmount due,16\n'
ITEMS = 'Service,Amount\nCompute,10\nStorage,10\n'
PAID = 'Payment received,6\n'


def formats(text):
    yield text.encode()
    yield text.replace(',', '\t').encode()
    rows = [line.split(',') for line in text.splitlines()]
    yield workbook({'Invoice': rows})
    records = [{f'column{i+1}':v for i,v in enumerate(row)} for row in rows]
    yield json.dumps(records).encode()
    yield '\n'.join(map(json.dumps,records)).encode()


class Schedules(TestCase):
    def exact(self, raw, **choices):
        v = review([raw], {'0':choices})[0]
        self.assertTrue(v['trust']['checkedBalance'], v)
        self.assertEqual(v['trust']['dispute'], 'disputed')
        self.assertEqual((v['total'],v['currency'],v['due']), ('20','GBP','16'))
        self.assertEqual(v['normalized']['payment'], '6')
        self.assertNotIn('Private', str(v))
        self.assertFalse(v['trust']['paymentAuthorized'])
        return v

    def held(self, text):
        v = review([text.encode()])[0]
        self.assertFalse(v['ready'], v)
        self.assertNotIn('due', v)
        self.assertNotIn('question', v['items'][0])
        self.assertEqual(v['trust']['dispute'], 'disputed')

    def test_quantity_services_and_explicit_provider_context(self):
        services = 'Service,Quantity,Unit price\nStorage,3,4\nHosting,2,4\n'
        priced = 'Service,Quantity,Unit price,Extended price\nStorage,3,4,12\nHosting,2,4,8\n'
        workloads = 'Provider,Workload,Line amount\nPrivateA,Storage,12\nPrivateB,Compute,8\n'
        for items in (services, priced, workloads):
            for raw in formats(COVER + items + TERMS + PAID):
                self.exact(raw)
            self.held(COVER + items + TERMS.replace('16','18') + PAID)
        self.held(COVER + priced.replace('4,8','4,10').replace('4,12','4,10') + TERMS + PAID)
        self.held(COVER + workloads.replace('Provider','Issuer') + TERMS + PAID)
        self.held(COVER.replace('Supplier,PrivateWork\n','') + workloads + TERMS + PAID)
        self.held(COVER + workloads.replace('PrivateA','Disputed payment') + TERMS + PAID)

    def register(self, detached=False, unallocated=False):
        items = 'Unassigned service batch\n' if detached else 'Service batch\nInvoice number,A5\n'
        register = 'Unallocated remittances\n' if unallocated else 'Remittances\n'
        header = 'Invoice number,Receipt ID,Payment amount,Payment date\n'
        receipts = (',PrivateR1,6,2025-10-21\n' if unallocated else
                    'A5,PrivateR1,3,2025-10-21\nA5,PrivateR2,3,2025-10-22\n')
        return COVER + TERMS + items + ITEMS + register + header + receipts

    def test_matching_and_multiple_receipts(self):
        text = self.register()
        for raw in formats(text):
            v = self.exact(raw)
            self.assertIn('2 receipts',str(v))
        self.exact((text + 'B5,PrivateR3,20,2026-10-12').encode())
        for old,new in [('A5,PrivateR1','B5,PrivateR1'), ('PrivateR2','privater1'),
                        ('2025-10-21','2025-02-30'), ('A5,PrivateR2',',PrivateR2'),
                        ('A5,Private','B5,Private'), ('Invoice number,A5\nService','Invoice number,B5\nService'),
                        ('A5,PrivateR2','a5,PrivateR2'), ('PrivateR1,3','PrivateR1,-3')]:
            self.held(text.replace(old,new))
        self.held(text + 'B5,PrivateR3,Invalid,2026-10-12')
        self.held(text.replace(TERMS,TERMS+PAID))
        self.held(text + 'Adjustment due,3')

    def test_independent_links_never_publish_a_partial_answer(self):
        for detached,unallocated in ((True,True),(False,True),(True,False)):
            text = self.register(detached,unallocated)
            for raw in formats(text):
                answers = {}
                for required in (['link'] if detached else []) + (['payment'] if unallocated else []):
                    v = review([raw], {'0':answers})[0]
                    self.assertNotIn('total',v)
                    self.assertNotIn('due',v)
                    self.assertEqual(v['trust']['dispute'],'disputed')
                    q = v['items'][0]['question']
                    self.assertEqual(q['key'], required)
                    declined = review([raw], {'0':answers | {required:'separate'}})[0]
                    self.assertNotIn('due', declined)
                    self.assertNotIn('question', declined['items'][0])
                    answers[required] = q['options'][0]['value']
                self.exact(raw, **answers)
                changed = text.replace('PrivateR1','PrivateR9').encode()
                self.assertFalse(review([changed], {'0':answers})[0]['ready'])
            self.held(text.replace('due,16','due,15'))
        self.held(self.register(False,True).replace(',PrivateR1','X2,PrivateR1'))

    def test_required_receipt_must_name_the_invoice(self):
        condition = 'Payment applied to this invoice,Yes — receipt required\n'
        register = self.register().replace(TERMS,condition + TERMS)
        self.exact((register + 'B5,PrivateR3,5,2026-01-01').encode())
        self.held(register.replace('A5,Private','B5,Private'))
        self.held(register.replace('Yes —','No —'))
        self.held(COVER + condition + ITEMS + TERMS + PAID)
        self.held(self.register(True,True).replace(TERMS,condition + TERMS))

    def test_service_labels_do_not_hide_units_or_controls(self):
        for label in ('Enterprise workspace','Provider K hosting'):
            self.exact((COVER + ITEMS.replace('Compute',label) + TERMS + PAID).encode())
        for label in ('Private workspace','Enterprise workspace credit','Provider K waived',
                      'Provider M','Provider M tokens','Provider K 1000 tokens','Provider M USD','Provider M rejected'):
            self.held(COVER + ITEMS.replace('Compute',label) + TERMS + PAID)
