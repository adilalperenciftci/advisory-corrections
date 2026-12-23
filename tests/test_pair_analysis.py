import unittest
from datetime import datetime

from study import compare_pair


def stamp(day):
    return int(datetime.fromisoformat(day + "T00:00:00+00:00").timestamp())


def state(start, fixed=None, *, withdrawn=None, cwe=()):
    events = [{"introduced": start}]
    if fixed:
        events.append({"fixed": fixed})
    return {
        "id": "GHSA-1111-2222-3333",
        "affected": [
            {
                "package": {"ecosystem": "PyPI", "name": "Example_Pkg"},
                "ranges": [{"type": "ECOSYSTEM", "events": events}],
            }
        ],
        "withdrawn": withdrawn,
        "database_specific": {"cwe_ids": list(cwe)},
    }


def revision(day, advisory):
    return {"commit": day, "time": stamp(day), "advisory": advisory}


def release(version, day):
    return {"version": version, "first_upload": day + "T00:00:00Z", "yanked": False}


class PairAnalysisTest(unittest.TestCase):
    def setUp(self):
        self.releases = [release("1.0", "2022-03-01"), release("2.0", "2022-03-02")]

    def test_missed_and_false_alarm(self):
        missed = [
            revision("2022-04-01", state("2.0")),
            revision("2022-04-10", state("1.0")),
        ]
        alarm = [
            revision("2022-04-01", state("1.0")),
            revision("2022-04-10", state("2.0")),
        ]
        self.assertEqual(
            compare_pair(missed, self.releases, "example-pkg")["outcome"], "missed"
        )
        self.assertEqual(
            compare_pair(alarm, self.releases, "example-pkg")["outcome"], "false_alarm"
        )

    def test_both_directions(self):
        history = [
            revision("2022-04-01", state("1.0", "2.0")),
            revision("2022-04-10", state("2.0")),
        ]
        self.assertEqual(
            compare_pair(history, self.releases, "example-pkg")["outcome"], "both"
        )

    def test_later_backport_is_not_a_candidate(self):
        releases = [release("1.0", "2022-03-01"), release("1.1", "2022-04-02")]
        history = [
            revision("2022-04-01", state("2.0")),
            revision("2022-04-10", state("1.1", "1.2")),
        ]
        result = compare_pair(history, releases, "example-pkg")
        self.assertEqual(result["candidate_versions"], ["1.0"])
        self.assertEqual(result["outcome"], "none")

    def test_delete_and_readd_same_answer_is_not_a_flip(self):
        history = [
            revision("2022-04-01", state("1.0", "2.0")),
            revision("2022-04-02", None),
            revision("2022-04-03", state("1.0", "2.0")),
        ]
        result = compare_pair(history, self.releases, "example-pkg")
        self.assertEqual(result["outcome"], "none")
        self.assertEqual(result["delete_readds"], 1)

    def test_short_reversion_is_counted_separately(self):
        history = [
            revision("2022-04-01", state("2.0")),
            revision("2022-04-03", state("1.0")),
            revision("2022-04-05", state("2.0")),
        ]
        result = compare_pair(history, self.releases, "example-pkg")
        self.assertEqual(result["outcome"], "none")
        self.assertTrue(result["reverted_within_7_days"])

    def test_withdrawn_and_cwe_are_separate(self):
        withdrawn = [
            revision("2022-04-01", state("2.0")),
            revision("2022-04-10", state("1.0", withdrawn="2022-04-10T00:00:00Z")),
        ]
        cwe = [revision("2022-04-01", state("1.0", cwe=("CWE-506",)))]
        self.assertEqual(
            compare_pair(withdrawn, self.releases, "example-pkg")["status"], "withdrawn"
        )
        self.assertEqual(
            compare_pair(cwe, self.releases, "example-pkg")["status"], "cwe_excluded"
        )


if __name__ == "__main__":
    unittest.main()
