"""Replay the browser comparator against independent Decimal arithmetic."""
from decimal import Decimal, localcontext
from itertools import product
import json
from pathlib import Path
import subprocess
import unittest

HERE = Path(__file__).parent


class RevisionArithmetic(unittest.TestCase):
    def test_signed_changes_and_absolute_distance(self):
        with localcontext() as ctx:
            ctx.prec = 48
            D = Decimal
            cases, expected = [], []
            # Zero through the supported 15-digit limit. Include both sides of
            # zero with equal and unequal gaps and residuals smaller than a cent.
            offsets = list(map(D, ('-2400', '-600', '-1', '-0.01', '-0.000000000001',
                                   '0', '0.000000000001', '0.01', '1', '600', '2400')))
            taxes = list(map(D, ('0', '0.000000000001', '0.01', '200')))
            for cost in map(D, ('2400', '240000.01', '999999999997000.999999999999')):
                for x, y, a, b in product(offsets, offsets, taxes, taxes):
                    def invoice(delta, tax):
                        return {k: format(v, 'f') for k, v in dict(before=cost+delta, tax=tax,
                                total=cost+delta+tax, delta=delta, cost=cost).items()}
                    cases.append([invoice(x, a), invoice(y, b)])
                    crossing = x*y < 0
                    kind = ('unchanged' if x == y else 'new' if not x else 'resolved' if not y
                            else 'equal' if x == -y else 'widened' if y*y > x*x else 'narrowed')
                    expected.append(([y-x, b-a, y+b-x-a, y-x], abs(y)-abs(x), crossing, kind))
            driver = """
const fs=require('fs'), vm=require('vm');
const compare=vm.runInNewContext(fs.readFileSync('revisions.js','utf8')+'\\ncompareInvoices');
const inputs=JSON.parse(fs.readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(inputs.map(([a,b])=>compare(a,b))));
"""
            results = json.loads(subprocess.check_output(
                ['node', '-e', driver], cwd=HERE, input=json.dumps(cases).encode()))
            self.assertEqual(len(results), len(expected))
            for i, result in enumerate(results):
                actual = ([D(row['change']) for row in result['rows']], D(result['sizeChange']),
                          result['directionChanged'], result['outcome'])
                self.assertEqual(actual, expected[i], cases[i])
