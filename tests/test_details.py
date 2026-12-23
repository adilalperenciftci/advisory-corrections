import unittest

from details import range_text, waits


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


if __name__ == "__main__":
    unittest.main()
