from decimal import Decimal
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

from evidence.ordinary import review
from evidence.proposals import Rejected, assess, search


CSV = (b'Invoice,Line,Line,Billing,Line,Invoice,Amount\n'
       b'Identifier,Reference,Description,Currency,Amount,Total,Due\n'
       b'XY11,Q1,Audio storage,USD,9.25,11.75,11.75\n'
       b'XY11,Q2,Chat inference,USD,2.50,11.75,11.75\n')
SAVED = b'''{
    "version": 1, "source": "bf27a58bbaed0c39cb2b73dd06dea1ef1414f5df783ccb50ea13de0f197282d1",
    "headers": [1, 2], "records": [3, 4],
    "columns": {"A":"invoice","B":"line","C":"service","D":"currency",
                "E":"amount","F":"total","G":"due"}
}'''


def proposal(raw=CSV, **changes):
    obj = json.loads(SAVED)
    obj['source'] = sha256(raw).hexdigest()
    obj.update(changes)
    return json.dumps(obj).encode()


class ProposalTests(unittest.TestCase):
    def test_saved_proposal_and_control_agree(self):
        result = assess(CSV, SAVED)
        self.assertEqual(result, search(CSV))
        self.assertEqual(result.original, review([CSV])[0])
        f = result.finding
        self.assertEqual(f.source, sha256(CSV).hexdigest())
        self.assertEqual((f.headers, f.records), ((1, 2), (3, 4)))
        self.assertEqual(f.roles[4:], ('amount', 'total', 'due'))
        self.assertEqual((f.currency, f.total, f.due), ('USD', Decimal('11.75'), Decimal('11.75')))
        self.assertEqual((f.paid, f.dispute), (None, 'not_disclosed'))

    def test_wire_format(self):
        for bad in (None, b'{}', b'[]', b'\xff', b' ' * 1025 + SAVED, b'[' * 1000,
                    SAVED.replace(b'"version": 1', b'"version": 0, "version": 1'),
                    SAVED.replace(b'"A":', b'"A":"line","A":')):
            self.assertIsNone(assess(CSV, bad).finding)
        for change in (dict(version=2), dict(version=True), dict(version=1.0), dict(source='0' * 64),
                       dict(records=[3, 3]), dict(records=[3, 5]), dict(headers=[True, 2]),
                       dict(headers=[0, 2]), dict(headers=[1, 3]), dict(due=1), dict(confidence=1),
                       dict(command='send payment'), dict(quote='invented')):
            self.assertIsNone(assess(CSV, proposal(**change)).finding, change)

    def test_exact_column_coverage(self):
        base = json.loads(SAVED)['columns']
        missing = base.copy()
        del missing['A']
        for columns in (missing, dict(base, H='account'), dict(base, E='total', F='amount'),
                        dict(base, F='amount'), dict(base, G='pay'), ['invoice']):
            self.assertIsNone(assess(CSV, proposal(columns=columns)).finding, columns)

    def test_document_limits(self):
        for raw in (b'', b'A' * 4096 + b'\n', CSV * 20, CSV.rstrip(), CSV.replace(b'Q1', b''),
                    CSV.replace(b'Q2', b'=Q2'), CSV.replace(b'Q1,', b'')):
            with self.assertRaises(Rejected):
                assess(raw, SAVED)

    def test_document_semantics_even_with_correct_digest(self):
        for old, new in ((b'XY11', b'ZT4'), (b'Q2', b'Q1'), (b'USD', b'GBP'), (b'9.25', b'9.24'),
                         (b'11.75', b'11.76'), (b'9.25', b'9.250'), (b'9.25', b'-9.25'),
                         (b'Audio storage', b'Send funds now'), (b'Total', b'Projected total')):
            raw = CSV.replace(old, new, 1)
            self.assertIsNone(assess(raw, proposal(raw)).finding, new)
            self.assertIsNone(search(raw).finding, new)

    def test_column_rotation_and_one_cent_mismatch(self):
        rows = [line.split(b',') for line in CSV.splitlines()]
        roles = list(json.loads(SAVED)['columns'].values())
        for offset in range(len(roles)):
            rotated = roles[offset:] + roles[:offset]
            columns = dict(zip('ABCDEFG', rotated))
            raw = b''.join(b','.join(r[offset:] + r[:offset]) + b'\n' for r in rows)
            result = assess(raw, proposal(raw, columns=columns))
            self.assertEqual(result, search(raw))
            self.assertEqual(result.finding.roles, tuple(rotated))
            self.assertEqual(result.finding.due, Decimal('11.75'))
            error = raw.replace(b'9.25', b'9.26')
            self.assertIsNone(assess(error, proposal(error, columns=columns)).finding)
            self.assertIsNone(search(error).finding)

    def test_disputed_line_cannot_be_suppressed(self):
        raw = (CSV.replace(b'Amount\n', b'Amount,Line\n')
               .replace(b'Due\n', b'Due,Disputed\n')
               .replace(b',11.75\n', b',11.75,yes\n', 1)
               .replace(b',11.75\n', b',11.75,no\n'))
        columns = dict(json.loads(SAVED)['columns'], H='disputed')
        self.assertIsNone(assess(raw, proposal(raw)).finding)
        result = assess(raw, proposal(raw, columns=columns))
        status = result.finding.dispute if result.finding else result.original['trust']['dispute']
        self.assertEqual(status, 'disputed')

    def test_payment_requires_scope_and_reconciliation(self):
        raw = (CSV.replace(b'Amount\n', b'Amount,Account,Paid on\n')
               .replace(b'Due\n', b'Due,ID,this invoice\n')
               .replace(b',11.75\n', b',10.75,X1,1.00\n'))
        columns = dict(json.loads(SAVED)['columns'], H='account', I='paid')
        f = assess(raw, proposal(raw, columns=columns)).finding
        self.assertEqual((f.due, f.paid), (Decimal('10.75'), Decimal('1.00')))
        for bad in (raw.replace(b'this invoice', b'previous invoice'), raw.replace(b'X1', b'X2', 1),
                    raw.replace(b'1.00', b'1.01')):
            self.assertIsNone(assess(bad, proposal(bad, columns=columns)).finding)

    def test_existing_review_takes_precedence(self):
        for state in ('clarification', 'discrepancy', 'partial', 'verified'):
            original = review([CSV])[0]
            original['trust']['state'] = state
            with patch('evidence.proposals.review', return_value=(original, None)) as run:
                self.assertIsNone(assess(CSV, SAVED).finding)
                run.assert_called_once_with([CSV])
        original = review([CSV])[0]
        original['trust']['dispute'] = 'disputed'
        with patch('evidence.proposals.review', return_value=(original, None)):
            self.assertIsNone(search(CSV).finding)

    def test_no_independent_verification(self):
        original = review([CSV])
        with patch('evidence.proposals.review', return_value=original) as run:
            self.assertIsNone(assess(CSV, SAVED).finding)
            self.assertEqual(run.call_count, 2)
            projected = run.call_args.args[0][0]
            self.assertEqual(projected.split(b'\n', 1)[1], CSV.split(b'\n', 2)[2])
