"""Independent arithmetic and scope checks for the anonymous Orbit disclosures."""
from unittest import TestCase, mock

from public import orbit


class Orbit(TestCase):
    def test_one_day_explains_the_service_gap_without_allocating_it_to_a_provider(self):
        pair = orbit.production()
        self.assertEqual(pair["usage"]["total"], str(28 * 7000))
        self.assertEqual(pair["statement"]["total"], str(27 * 7000 + 9400))
        for kind, provider, amount in (("usage", "ALL", "7000"), ("statement", "Harbor", "9400")):
            self.assertEqual(pair[kind]["rows"][-1], dict(
                date="2025-03-25", number=29, line="L27", provider=provider, amount=amount))
        with mock.patch.object(orbit.close_math, "differences", return_value=[]):
            with self.assertRaisesRegex(ValueError, "Production"):
                orbit.render()

    def test_correction_preserves_issued_forecast(self):
        first, revised = orbit.research()
        recorded = 4100 + 6 * 4500 + 7 * 8000
        self.assertEqual(first["outlook_exact"], str(7 * 4500 + 23 * 8000))
        self.assertEqual(revised["projected_exact"], str(recorded + 16 * 8000))
        self.assertEqual(revised["outlook_exact"], str(recorded + sum(8650 + i * 325 for i in range(16))))
        with mock.patch.object(orbit.watch_math, "evaluate", return_value=first):
            with self.assertRaisesRegex(ValueError, "Research"):
                orbit.render()
