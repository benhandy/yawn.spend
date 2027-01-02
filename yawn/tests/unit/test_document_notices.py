import json
from unittest import TestCase

from evidence.ordinary import review


class DocumentNotices(TestCase):
    def test_positive_warning_independent_of_money(self):
        base = dict(invoice='B',currency='EUR',service='Storage',amount='1.250',
                    invoiceTotal='1.250',due='1.100',disputed='yes')
        for changes in ({},dict(amount='50',invoiceTotal='50',due='55',amountPaid='-5'),
                        dict(currency=''),dict(unitPrice='100',quantity='oops')):
            row = base | changes
            for raw in [json.dumps([row]).encode(), (','.join(row)+'\n'+','.join(row.values())).encode()]:
                view, follow = review([raw])
                self.assertIsNone(follow)
                self.assertEqual(view['trust']['dispute'],'disputed',view)
                self.assertIn('dispute',view['detail'])
                self.assertFalse(view['ready'])
                self.assertNotIn('due',view)

    def test_conflict_is_a_warning_without_asserting_status(self):
        view = review([b'invoice,currency,service,amount,invoiceTotal,due,disputed,disputeStatus\n'
                       b'X,USD,Seats,2,2,2,true,no'])[0]
        self.assertEqual(view['trust']['dispute'],'unknown')
        self.assertIn('disagree',view['detail'])
        self.assertFalse(view['ready'])

    def test_status_value_is_not_a_new_header(self):
        v = review([b'Invoice,Currency,Service,Amount,InvoiceTotal,Due,Dispute status\n'
                    b'A,USD,Compute,invalid,15,15,Disputed'])[0]
        self.assertEqual(v['trust']['dispute'],'disputed')
        self.assertFalse(v['ready'])

    def test_document_status_survives_vertical_layout_and_usage_only(self):
        for raw in [b'Invoice,I9\nDispute status,Disputed\nModel,Requests,Latency (ms)\nStorage,12,30',
                    b'[{"column1":"Dispute status","column2":"Disputed"},'
                    b'{"column1":"Unrecognized","column2":"value"}]']:
            view = review([raw])[0]
            self.assertEqual(view['trust']['dispute'],'disputed',view)
            self.assertFalse(view['trust']['checkedBalance'])

    def test_summary_warning_survives_disagreeing_settlement(self):
        record = dict(invoice='I1', currency='USD', invoice_dispute_status='Disputed',
                      charges_subtotal='10', service='Storage', amount='10', amount_due='11')
        for raw in [json.dumps(record).encode(), (','.join(record)+'\n'+','.join(record.values())).encode()]:
            view = review([raw])[0]
            self.assertFalse(view['trust']['checkedBalance'])
            self.assertEqual(view['trust']['dispute'],'disputed')
            self.assertNotIn('due',view)
