import unittest

from code_cases import class_from_answer


class CodeCaseTest(unittest.TestCase):
    def test_classification_uses_later_and_first_verdicts(self):
        self.assertEqual(class_from_answer("affected", False, True), "real_correction")
        self.assertEqual(class_from_answer("safe", False, True), "wrong_change")
        self.assertEqual(class_from_answer("safe", True, False), "real_correction")
        self.assertEqual(class_from_answer("affected", True, False), "wrong_change")
        self.assertEqual(class_from_answer(None, False, True), "no_answer")

    def test_unexpected_answer_is_an_error(self):
        with self.assertRaises(ValueError):
            class_from_answer("unknown", False, True)


if __name__ == "__main__":
    unittest.main()
