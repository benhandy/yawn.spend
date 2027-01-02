import unittest
from io import StringIO
from evaluation.trial_log import summarize


class Worksheet(unittest.TestCase):
    def summarize(self, rows):
        return list(summarize(StringIO("source,cycle,metric,value\n" + rows)))

    def test_separate_measured_and_reported(self):
        result = self.summarize("synthetic,1,lead,10\nobserved,1,lead,20\nobserved,1,lead,40\n"
                                "self_report,2,useful,1\nself_report,2,useful,0")
        self.assertEqual(len(result), 3)
        self.assertIn("median 30.0", result[0])
        self.assertIn("1/2 yes", result[1])

    def test_reject_invented_demand_and_text(self):
        for line in ["synthetic,1,consider_payment,1", "observed,1,first_result,private",
                     "self_report,2,lead,1", "observed,2,first_attempt,2", "observed,3,lead,2"]:
            with self.assertRaises(ValueError):
                self.summarize(line)
