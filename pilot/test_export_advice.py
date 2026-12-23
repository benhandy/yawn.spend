from unittest import TestCase

from pilot.finance import Hold, parse


class ExportAdvice(TestCase):
    def test_rejected_headers_get_fixed_guidance(self):
        for column, expected in (
            ('linkedAccountId', 'payer total'),
            ('amount_micros', 'major currency units'),
            ('payment_date', 'settlement'),
            ('inputTokens', 'billed amounts'),
            ('invoice_number', 'daily breakdown'),
            ('unknown', 'four headings'),
        ):
            with self.subTest(column=column):
                raw = f'date,provider,{column},currency,Confidential\n2026-01-01,Sun,4,USD,A\n'
                with self.assertRaisesRegex(Hold, expected) as error:
                    parse(raw.encode(), 'csv')
                self.assertNotIn('Confidential', str(error.exception))

    def test_source_specific_holds(self):
        from evaluation.provider_study.panel import cases

        expected = {
            'holdout-rollup': 'payer total', 'holdout-regional': 'unit prices',
            'holdout-reservation': 'upfront fee', 'holdout-wallet': 'Funding',
            'holdout-dual-unit': 'currency columns', 'holdout-local': 'locale',
            'holdout-banner': 'row 1',
        }
        for case in cases('holdout'):
            if case['id'] in expected:
                ext, data = case['files'][0]
                with self.subTest(case=case['id']), self.assertRaisesRegex(Hold, expected.pop(case['id'])):
                    parse(data, ext)
        self.assertFalse(expected)
