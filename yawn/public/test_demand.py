"""Independent integer checks against the bundled task log and contract."""
from html import unescape
import json
import unittest

from public.build import projections


class TaskDemand(unittest.TestCase):
    def test_every_volume(self):
        stops = json.loads(unescape(projections()))
        self.assertEqual(len(stops), 21)
        for daily in range(600, 1201, 30):
            case = stops[str(daily)]
            tasks = daily * 12
            credits = tasks * 60
            over = max(credits - 552000, 0)
            self.assertEqual(case["tasks"], f"{tasks:,}")
            self.assertEqual(case["outside"], f"{max(tasks - 9200, 0):,}")
            self.assertEqual(case.get("reserve"), None if over else f"{9200 - tasks:,}")
            self.assertEqual(case["demand"], f"{credits:,}")
            self.assertEqual(case["cost"], f"{over // 40:,}.00")
            self.assertEqual(case["first_over"], f"{19 + 9200 // daily} Apr 2026" if over else "Within allowance")
