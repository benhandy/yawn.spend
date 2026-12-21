"""A shared identifier permits a question, never a forced consolidation."""
import csv
from io import StringIO
import json
from unittest import TestCase

from benchmark.workbook import workbook
from evidence.ordinary import review


BILL = dict(Invoice='Private91', Currency='EUR', InvoiceTotal='30', AmountDue='30')
LINES = [BILL | dict(Service='Hosting', Charge='12', BillingPeriod='2025-12'),
         BILL | dict(Service='Storage', Charge='18', BillingPeriod='2026-01')]


def table(rows, delimiter=','):
    text = StringIO()
    writer = csv.DictWriter(text, list(rows[0]), delimiter=delimiter)
    writer.writeheader()
    writer.writerows(rows)
    return text.getvalue().encode()


def read(raw, **answers):
    return review([raw], {'0': answers})[0]


class Scope(TestCase):
    def ask(self, raw):
        view = read(raw)
        self.assertEqual(view['trust']['state'], 'clarification', view)
        self.assertNotIn('due', view)
        self.assertNotIn('total', view)
        self.assertNotIn('evidence', view)
        self.assertFalse(view['trust']['checkedBalance'])
        self.assertNotIn('Private', str(view))
        question = view['items'][0]['question']
        self.assertEqual(question['key'], 'link')
        self.assertIn('EUR ', question['options'][0]['detail'])
        self.assertTrue(all(c['mode'] == 'conditional' for c in view['assertions']))
        declined = read(raw, link='separate')
        self.assertFalse(declined['ready'])
        self.assertNotIn('question', declined['items'][0])
        self.assertNotIn('due', declined)
        return question['options'][0]['value']

    def blocked(self, rows):
        view = read(table(rows))
        self.assertFalse(view['ready'], view)
        self.assertNotIn('question', view['items'][0])
        self.assertNotIn('due', view)

    def test_period_is_only_a_line_interpretation(self):
        for raw in (table(LINES), table(LINES[::-1], '\t'), json.dumps(LINES).encode(),
                    workbook({'Invoice': [list(BILL) + ['Service','Charge','BillingPeriod'],
                                          *[list(r.values()) for r in LINES]]})):
            token = self.ask(raw)
            question = read(raw)['items'][0]['question']
            self.assertIn('2025-12', str(question))
            self.assertIn('2026-01', str(question))
            result = read(raw, link=token)
            self.assertEqual((result['total'], result['due']), ('30', '30'))
            self.assertEqual(result['trust']['facts']['period'], 'user_confirmed')
            self.assertEqual(result['trust']['facts']['statementPeriod'], 'unknown')
            self.assertNotIn('Private', str(result))
            self.assertFalse(result['trust']['paymentAuthorized'])
            self.assertFalse(read(table(LINES).replace(b'2025-12', b'2025-10'), link=token)['ready'])
            self.assertFalse(read(raw, link=token, numbers='comma')['ready'])

    def test_period_scope_rejects_contradictions_before_asking(self):
        for change in (dict(Charge='11'), dict(Currency='USD'), dict(Invoice='Other'),
                       dict(BillingPeriod='2025-13'), dict(AmountDue='29'), dict(InvoiceTotal='60')):
            self.blocked([LINES[0], LINES[1] | change])
        for label in ('Issuer','BillTo','Account','Revision','Workspace','StatementPeriod'):
            self.blocked([r | {label:str(i)} for i, r in enumerate(LINES)])
        self.blocked([r | dict(AmountDue='29') for r in LINES])
        self.blocked([r | dict(LineID='Same') for r in LINES])
        self.blocked([r | dict(Provider=str(i)) for i, r in enumerate(LINES)])

    def test_explicit_service_period_needs_no_answer(self):
        raw = table(LINES).replace(b'BillingPeriod', b'ServicePeriod')
        self.assertTrue(read(raw)['trust']['checkedBalance'])
