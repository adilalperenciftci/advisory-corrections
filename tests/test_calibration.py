import unittest

from calibration import summarize_calibration


class CalibrationTest(unittest.TestCase):
    def test_predictions_are_grouped_by_answer_type(self):
        rows = [
            ["A", "alpha", "affected", "safe"],
            ["B", "beta", "safe", "affected"],
            ["C", "gamma", None, "safe"],
            ["D", "delta", None],
        ]
        result = summarize_calibration(rows)
        self.assertEqual(result["advisories"], 4)
        self.assertEqual(result["eligible_advisories"], 3)
        self.assertEqual(result["answer_opportunities"], 6)
        self.assertEqual(result["no_answer"], 1)
        self.assertEqual(result["answers"], 5)
        self.assertEqual(result["correct"], 3)
        self.assertEqual(result["by_answer"]["affected"]["correct"], 1)
        self.assertEqual(result["by_answer"]["affected"]["answers"], 2)
        self.assertEqual(result["by_answer"]["safe"]["correct"], 2)
        self.assertEqual(result["by_answer"]["safe"]["answers"], 3)
        self.assertEqual(len(result["wrong"]), 2)
        self.assertFalse(result["usable_at_90_percent"])


if __name__ == "__main__":
    unittest.main()
