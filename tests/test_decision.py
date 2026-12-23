import unittest

from decision import decide


class DecisionTest(unittest.TestCase):
    def test_go_requires_both_fixed_thresholds(self):
        self.assertEqual(decide(100, 24, 30), "GO")
        self.assertEqual(decide(99, 24, 30), "UNCLEAR")
        self.assertEqual(decide(100, 23, 30), "UNCLEAR")

    def test_stop_uses_strict_lower_bounds(self):
        self.assertEqual(decide(39, 30, 30), "STOP")
        self.assertEqual(decide(100, 14, 30), "STOP")
        self.assertEqual(decide(40, 15, 30), "UNCLEAR")

    def test_incomplete_sample_is_unclear_even_with_stop_count(self):
        self.assertEqual(decide(39, 0, 29), "UNCLEAR")
        self.assertEqual(decide(100, 29, 29), "UNCLEAR")

    def test_invalid_counts_fail(self):
        with self.assertRaises(ValueError):
            decide(100, 31, 30)
        with self.assertRaises(ValueError):
            decide(-1, 0, 30)


if __name__ == "__main__":
    unittest.main()
