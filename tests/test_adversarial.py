import random
import unittest

from packaging.version import Version

from study import canonical_name, compare_pair, is_affected, stable_releases
from tests.test_pair_analysis import release, revision, state
from tools.audit_adversarial import audit_rows


class AdversarialTest(unittest.TestCase):
    def test_upload_offsets_are_compared_at_the_exact_first_review_instant(self):
        releases = [
            {"version": "1.0", "first_upload": "2022-04-01T02:00:00+02:00"},
            {"version": "1.1", "first_upload": "2022-03-31T19:59:59-04:00"},
            {"version": "1.2", "first_upload": "2022-03-31T20:00:01-04:00"},
        ]
        history = [
            revision("2022-04-01", state("2.0")),
            revision("2022-04-10", state("1.0")),
        ]
        result = compare_pair(history, releases, "example-pkg")
        self.assertEqual(result["candidate_versions"], ["1.0", "1.1"])
        self.assertEqual(result["outcome"], "missed")

    def test_pep440_prereleases_invalid_names_and_epochs(self):
        releases = [
            {"version": value}
            for value in (
                "1.0rc1",
                "1.0.dev1",
                "1.0.post1",
                "1!1.0",
                "1.6.5ubuntu0.1",
                "2.0",
            )
        ]
        self.assertEqual(
            [item["version"] for _, item in stable_releases(releases)],
            ["1.0.post1", "2.0", "1!1.0"],
        )
        entry = state("1!1.0", "1!2.0")["affected"][0]
        self.assertTrue(is_affected(entry, Version("1!1.0")))
        self.assertFalse(is_affected(entry, Version("1!2.0")))

    def test_package_spelling_normalizes_but_a_real_rename_is_removed(self):
        first = state("2.0")
        same_project = state("1.0")
        same_project["affected"][0]["package"]["name"] = "example.pkg"
        history = [revision("2022-04-01", first), revision("2022-04-10", same_project)]
        result = compare_pair(history, [release("1.0", "2022-03-01")], "EXAMPLE-PKG")
        self.assertEqual(result["outcome"], "missed")
        renamed = state("1.0")
        renamed["affected"][0]["package"]["name"] = "different-project"
        history[-1] = revision("2022-04-10", renamed)
        self.assertEqual(
            compare_pair(history, [release("1.0", "2022-03-01")], "example-pkg")[
                "status"
            ],
            "package_removed",
        )
        rng = random.Random(20261223)
        for _ in range(100):
            name = "A" + "".join(rng.choice("abc-_.") for _ in range(20))
            self.assertEqual(canonical_name(canonical_name(name)), canonical_name(name))

    def test_missing_or_post_review_releases_cannot_be_called_safe(self):
        history = [
            revision("2022-04-01", state("2.0")),
            revision("2022-04-10", state("1.0")),
        ]
        self.assertEqual(
            compare_pair(history, [], "example-pkg")["status"], "missing_releases"
        )
        self.assertEqual(
            compare_pair(history, [release("1.0", "2022-04-02")], "example-pkg")[
                "status"
            ],
            "no_prior_releases",
        )

    def test_bulk_and_project_concentration_are_counted_by_advisory(self):
        rows = [
            {
                "id": f"GHSA-{number}",
                "package": "shared" if number < 9 else "other",
                "status": "eligible",
                "outcome": "missed",
                "changes": [{"commit": "bulk"}],
            }
            for number in range(10)
        ]
        rows.append(
            {
                "id": "GHSA-0",
                "package": "other",
                "status": "eligible",
                "outcome": "none",
                "changes": [],
            }
        )
        result = audit_rows(rows)
        self.assertEqual(result["flipped_advisories"], 10)
        self.assertEqual(result["bulk_commits"], {"bulk": 10})
        self.assertEqual(result["top_project"]["flipped_advisories"], 9)
        self.assertEqual(result["top_project"]["without_top_flipped"], 1)
        self.assertEqual(result["top_project"]["without_top_eligible"], 2)


if __name__ == "__main__":
    unittest.main()
