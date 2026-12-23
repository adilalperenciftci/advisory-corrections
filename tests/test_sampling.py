import unittest

from sampling import select_sample


def case(advisory_id, package, answer):
    return {"id": advisory_id, "package": package, "answer": answer}


class SamplingTest(unittest.TestCase):
    def test_seeded_packages_and_first_answered_advisory(self):
        cases = [
            case("A2", "alpha", "safe"),
            case("A1", "alpha", None),
            case("B1", "beta", "affected"),
            case("C1", "gamma", "safe"),
        ]
        first = select_sample(cases, seed=7, target=3)
        second = select_sample(cases, seed=7, target=3)
        self.assertEqual(first, second)
        self.assertEqual(
            {item["package"] for item in first}, {"alpha", "beta", "gamma"}
        )
        self.assertIn(
            ("A2", "alpha"), {(item["id"], item["package"]) for item in first}
        )

    def test_rejected_evidence_draws_next_advisory(self):
        cases = [
            case("A1", "alpha", "safe"),
            case("A2", "alpha", "affected"),
            case("B1", "beta", "safe"),
        ]
        selected = select_sample(cases, seed=7, target=2, rejected={("A1", "alpha")})
        self.assertIn(
            ("A2", "alpha"), {(item["id"], item["package"]) for item in selected}
        )
        self.assertNotIn(
            ("A1", "alpha"), {(item["id"], item["package"]) for item in selected}
        )

    def test_rejected_package_does_not_reshuffle_other_packages(self):
        cases = [case("A1", f"package-{number}", "safe") for number in range(8)]
        initial = select_sample(cases, seed=7, target=3)
        rejected = {(initial[1]["id"], initial[1]["package"])}
        replacement = select_sample(cases, seed=7, target=3, rejected=rejected)
        self.assertEqual(replacement[:1], initial[:1])
        self.assertEqual(replacement[1], initial[2])


if __name__ == "__main__":
    unittest.main()
