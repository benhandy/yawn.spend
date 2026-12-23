"""Independent integer oracle for the frozen fictional credit plan."""
import unittest
from itertools import accumulate

from public.pace import render, scenarios


def money(cents):
    return f"{cents // 100}.{cents % 100:02}"


class PaceTest(unittest.TestCase):
    def test_every_public_choice(self):
        history = [250, 310, 260, 290, 270, 280, 300, 440, 480, 500, 520, 550, 560, 590]
        base, cases = scenarios()
        self.assertEqual([int(p["daily"]) for p in base["points"][:14]], history)
        self.assertEqual(base["deadline"].isoformat(), "2025-04-19")
        self.assertEqual(len(cases), 144)
        for rate in range(360, 521, 20):
            immediate = max(sum(history) + 16 * rate - 12000, 0) * 6
            for delay in range(16):
                with self.subTest(rate=rate, delay=delay):
                    case = cases[f"{rate}-{delay}"]
                    days = history + [520] * delay + [rate] * (16 - delay)
                    totals = list(accumulate(days))
                    excess = max(totals[-1] - 12000, 0) * 6
                    first = next((i for i, v in enumerate(totals, 1) if v > 12000), None)
                    left = 12000 - totals[13 + delay]
                    safe = left * 100 // (16 - delay)
                    self.assertEqual(case["safe"], money(safe).rstrip("0").rstrip(".") if safe >= 0 else "")
                    self.assertEqual(case["feasible"], left >= 360 * (16 - delay))
                    self.assertEqual(case["start"], 15 + delay)
                    self.assertEqual(case["cost"], money(excess))
                    self.assertEqual(case["extra"], money(excess - immediate))
                    self.assertEqual(case["finish"], f"{totals[-1]:,}")
                    self.assertEqual(case["over"], first)
                    self.assertEqual(case["path"], " ".join(
                        f"{i * 100},{14400 - totals[i - 1]}" for i in (14, 14 + delay, 30)))

    def test_static_fallback(self):
        fragment = render()
        self.assertLess(len(fragment.encode()), 50000)
        for label in ("$115.20", "13,920 credits", "27 April", "12,000 included", "5,600 credits"):
            self.assertIn(label, fragment)
        self.assertNotIn("<script", fragment)
