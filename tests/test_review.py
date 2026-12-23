import unittest

from review import apply_review, summarize_review


def case(advisory_id, package, answer, classification, direction="missed"):
    return {
        "id": advisory_id,
        "package": package,
        "answer": answer,
        "class": classification,
        "direction": direction,
    }


class ReviewTest(unittest.TestCase):
    def test_rejected_line_match_becomes_no_answer_with_reason(self):
        raw = [
            case("A1", "alpha", "safe", "real_correction"),
            case("B1", "beta", "affected", "wrong_change", "false_alarm"),
        ]
        reviewed = apply_review(
            raw, [{"id": "A1", "package": "alpha", "reason": "unrelated line"}]
        )
        self.assertEqual(raw[0]["answer"], "safe")
        self.assertIsNone(reviewed[0]["answer"])
        self.assertEqual(reviewed[0]["class"], "no_answer")
        self.assertEqual(reviewed[0]["review_reason"], "unrelated line")
        self.assertEqual(
            summarize_review(reviewed)["classes"],
            {"no_answer": 1, "wrong_change": 1},
        )

    def test_unknown_or_duplicate_rejection_fails(self):
        raw = [case("A1", "alpha", "safe", "real_correction")]
        with self.assertRaises(ValueError):
            apply_review(raw, [{"id": "B1", "package": "beta", "reason": "bad"}])
        with self.assertRaises(ValueError):
            apply_review(
                raw,
                [
                    {"id": "A1", "package": "alpha", "reason": "bad"},
                    {"id": "A1", "package": "alpha", "reason": "bad"},
                ],
            )


if __name__ == "__main__":
    unittest.main()
