import unittest

from .forecast_walk import stories


class Walk(unittest.TestCase):
    def test_no_peeking_and_identical_histories(self):
        growth, early, spike, sustained, provider, shock = stories()
        self.assertEqual(spike["snapshot"], sustained["snapshot"])
        self.assertEqual(spike["close"], "$154,700")
        self.assertEqual(sustained["close"], "$215,500")
        self.assertEqual(growth["snapshot"]["outlook"], "$208,000")
        self.assertEqual(growth["snapshot"]["sheet"], "$156,000")
        self.assertEqual(growth["first"]["Workspace"], 17)
        self.assertEqual(early["snapshot"]["signals"], ["Spreadsheet"])
        self.assertEqual(provider["snapshot"]["signals"], ["Provider"])
        self.assertFalse(shock["snapshot"]["signals"])
        self.assertEqual(shock["crossing"], 29)
        self.assertTrue(all(t > 29 for t in shock["first"].values()))
