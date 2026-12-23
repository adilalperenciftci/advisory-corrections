import unittest

from packaging.version import Version

from details import fix_counts, named_fixes, range_text, waits


def pair(advisory, package, flips, t0=0, status="eligible"):
    return {
        "id": advisory,
        "package": package,
        "status": status,
        "t0": t0,
        "flipped": [
            {"version": version, "first": first, "later": not first}
            for version, first, _ in flips
        ],
        "lasting": {version: {"time": time} for version, _, time in flips},
    }


class DetailsTest(unittest.TestCase):
    def test_waits_count_an_advisory_once_with_its_earliest_edit(self):
        day = 86400
        rows = [
            pair("A", "one", [("1.0", False, 100 * day), ("1.1", False, 400 * day)]),
            pair("A", "two", [("2.0", False, 20 * day)]),
            pair("B", "one", [("1.0", False, 500 * day), ("0.9", True, 3 * day)]),
            pair("C", "one", [("1.0", False, 900 * day)], status="withdrawn"),
            pair("D", "one", []),
        ]
        result = waits(rows)
        self.assertEqual(
            result["missed"],
            {
                "advisories": 2,
                "median_days": 260,
                "max_days": 500,
                "over_90_days": 1,
                "over_365_days": 1,
            },
        )
        self.assertEqual(result["false_alarm"]["advisories"], 1)
        self.assertEqual(result["false_alarm"]["max_days"], 3)

    def test_range_text(self):
        def part(*events):
            return {"ranges": [{"events": list(events)}]}

        self.assertEqual(range_text([part({"introduced": "0"}, {"fixed": "2"})]), "< 2")
        self.assertEqual(
            range_text(
                [
                    part({"introduced": "1"}, {"fixed": "1.5"}),
                    part({"introduced": "2"}, {"last_affected": "2.3"}),
                ]
            ),
            ">= 1, < 1.5 or >= 2, <= 2.3",
        )
        self.assertEqual(range_text([part({"introduced": "0"})]), "all versions")

    def test_named_fixes_ignore_open_ranges_and_commit_ranges(self):
        parts = [
            {
                "ranges": [
                    {"type": "ECOSYSTEM", "events": [{"introduced": "0"}]},
                    {
                        "type": "ECOSYSTEM",
                        "events": [{"introduced": "1"}, {"fixed": "1.2.0"}],
                    },
                    {"type": "GIT", "events": [{"introduced": "0"}, {"fixed": "ab"}]},
                ]
            },
            {},
        ]
        self.assertEqual(named_fixes(parts), {Version("1.2")})

    def test_fix_counts_use_the_advisory_as_the_unit(self):
        def item(advisory, fixes, releases):
            return {
                "id": advisory,
                "fixes": set(map(Version, fixes)),
                "releases": set(map(Version, releases)),
            }

        self.assertEqual(
            fix_counts(
                [
                    item("A", ["2.0"], ["2.0", "2.1"]),
                    item("A", [], ["7"]),
                    item("B", ["3.0"], ["3.1"]),
                    item("C", [], ["1.0"]),
                ]
            ),
            {
                "advisories": 3,
                "named_fix_changed": 1,
                "other_release": 2,
                "no_fix_named": 1,
            },
        )


if __name__ == "__main__":
    unittest.main()
