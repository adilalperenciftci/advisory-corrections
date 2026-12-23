import unittest

from estimates import aalen_johansen, age_breakdown, bootstrap_summary, curve_cases

DAY = 86400
START = 1646092800


def eligible(advisory_id, package, outcome, t0=START, event=None):
    return {
        "id": advisory_id,
        "package": package,
        "status": "eligible",
        "outcome": outcome,
        "t0": t0,
        "lasting": {"1.0": {"time": event}} if event else {},
        "bulk_dependent": False,
    }


class BootstrapTest(unittest.TestCase):
    def test_advisory_age_uses_earliest_eligible_package(self):
        rows = [
            eligible("A", "alpha", "missed", START - DAY),
            eligible("A", "beta", "false_alarm", START + DAY),
            eligible("B", "beta", "false_alarm", START + DAY),
            eligible("C", "alpha", "none", START - DAY),
        ]
        ages = age_breakdown(rows, START)
        self.assertEqual(ages["older"]["advisories"], 2)
        self.assertEqual(ages["older"]["flipped"], 1)
        self.assertEqual(ages["newer"]["advisories"], 1)
        self.assertEqual(ages["newer"]["flipped"], 1)
        self.assertEqual(ages["mixed_start_advisories"], 1)

    def test_false_alarm_only_is_not_lost(self):
        result = bootstrap_summary(
            [eligible("D", "delta", "false_alarm")], iterations=20, seed=7
        )
        for unit in ("advisories", "pairs"):
            self.assertEqual(result[unit]["metrics"]["false_alarm"]["count"], 1)
            self.assertEqual(result[unit]["metrics"]["any"]["count"], 1)
            self.assertEqual(result[unit]["metrics"]["missed"]["count"], 0)

    def test_advisory_union_and_package_clusters(self):
        rows = [
            eligible("A", "alpha", "missed"),
            eligible("A", "beta", "false_alarm"),
            eligible("B", "alpha", "none"),
            eligible("C", "beta", "missed"),
        ]
        first = bootstrap_summary(rows, iterations=120, seed=7)
        second = bootstrap_summary(rows, iterations=120, seed=7)
        self.assertEqual(first, second)
        advisory = first["advisories"]
        self.assertEqual(advisory["denominator"], 3)
        self.assertEqual(advisory["packages"], 2)
        self.assertEqual(advisory["metrics"]["both"]["count"], 1)
        self.assertEqual(advisory["metrics"]["missed"]["count"], 2)
        self.assertEqual(advisory["metrics"]["false_alarm"]["count"], 1)
        self.assertEqual(advisory["metrics"]["any"]["count"], 2)
        self.assertEqual(first["pairs"]["denominator"], 4)
        self.assertEqual(first["pairs"]["metrics"]["any"]["count"], 3)
        for metric in advisory["metrics"].values():
            self.assertLessEqual(metric["ci95"][0], metric["share"])
            self.assertGreaterEqual(metric["ci95"][1], metric["share"])


class CurveTest(unittest.TestCase):
    def test_competing_events_ties_and_censoring(self):
        cases = [
            {"duration_days": 1, "cause": "missed"},
            {"duration_days": 1, "cause": "false_alarm"},
            {"duration_days": 1, "cause": "withdrawn"},
            {"duration_days": 2, "cause": "censored"},
        ]
        curve = aalen_johansen(cases, ticks=[0, 1, 2])
        self.assertEqual(curve["at_risk"], {"0": 4, "1": 4, "2": 1})
        self.assertEqual(curve["times"], [0, 1])
        self.assertEqual(curve["cumulative"]["missed"], [0, 0.25])
        self.assertEqual(curve["cumulative"]["false_alarm"], [0, 0.25])
        self.assertEqual(curve["cumulative"]["withdrawn"], [0, 0.25])
        self.assertEqual(curve["cumulative"]["both"], [0, 0])

    def test_both_cause_contributes_to_both_displayed_lines(self):
        cases = [
            {"duration_days": 1, "cause": "both"},
            {"duration_days": 2, "cause": "missed"},
        ]
        curve = aalen_johansen(cases, ticks=[0, 1, 2])
        self.assertEqual(curve["display"]["missed"][-1], 1)
        self.assertEqual(curve["display"]["false_alarm"][-1], 0.5)

    def test_one_advisory_case_and_prior_release_for_withdrawal(self):
        rows = [
            eligible("A", "alpha", "missed", event=START + 2 * DAY),
            eligible("A", "beta", "false_alarm", START + DAY, START + 3 * DAY),
            eligible("B", "alpha", "none"),
            {
                "id": "C",
                "package": "alpha",
                "status": "withdrawn",
                "t0": START,
                "withdrawal_time": START + 4 * DAY,
            },
            {
                "id": "D",
                "package": "late",
                "status": "withdrawn",
                "t0": START,
                "withdrawal_time": START + 4 * DAY,
            },
        ]
        releases = {
            "alpha": [{"version": "1.0", "first_upload": "2022-02-28T00:00:00Z"}],
            "late": [{"version": "1.0", "first_upload": "2022-03-02T00:00:00Z"}],
        }
        cases = curve_cases(rows, releases, START, START + 10 * DAY)
        self.assertEqual([case["id"] for case in cases], ["A", "B", "C"])
        self.assertEqual(
            [case["cause"] for case in cases], ["both", "censored", "withdrawn"]
        )
        self.assertEqual(cases[0]["duration_days"], 2)
        self.assertEqual(cases[1]["duration_days"], 10)


if __name__ == "__main__":
    unittest.main()
