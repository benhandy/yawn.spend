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
