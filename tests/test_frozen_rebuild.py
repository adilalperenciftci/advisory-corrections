import gzip
import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

from tools.build_first_last import build


def stamp(day):
    return int(
        datetime.fromisoformat(day + "T00:00:00").replace(tzinfo=UTC).timestamp()
    )


def state(advisory_id, package, start, fixed=None, *, withdrawn=None):
    events = [{"introduced": start}]
    if fixed is not None:
        events.append({"fixed": fixed})
    return {
        "id": advisory_id,
        "affected": [
            {
                "package": {"ecosystem": "PyPI", "name": package},
                "ranges": [{"type": "ECOSYSTEM", "events": events}],
            }
        ],
        "withdrawn": withdrawn,
    }


def release(version, day):
    return {"version": version, "first_upload": day + "T00:00:00Z", "yanked": False}


class FrozenRebuildTest(unittest.TestCase):
    def test_handmade_histories_keep_distinct_outcomes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = root / "data"
            data.mkdir()
            histories = {
                "missed": [("2022-04-01", "2.0", None), ("2022-04-10", "1.0", None)],
                "false": [("2022-04-01", "1.0", None), ("2022-04-10", "2.0", None)],
                "both": [("2022-04-01", "1.0", "2.0"), ("2022-04-10", "2.0", None)],
                "deleted": [
                    ("2022-04-01", "1.0", "2.0"),
                    ("2022-04-02", None, None),
                    ("2022-04-03", "1.0", "2.0"),
                ],
                "backport": [("2022-04-01", "2.0", None), ("2022-04-10", "1.1", "1.2")],
                "withdrawn": [("2022-04-01", "2.0", None), ("2022-04-10", "1.0", None)],
                "reverted": [
                    ("2022-04-01", "2.0", None),
                    ("2022-04-03", "1.0", None),
                    ("2022-04-05", "2.0", None),
                ],
            }
            blobs = []
            events = []
            releases = {}
            for number, (package, revisions) in enumerate(histories.items()):
                advisory_id = f"GHSA-0000-0000-{number:04d}"
                releases[package] = [
                    release("1.0", "2022-03-01"),
                    release("2.0", "2022-03-02"),
                ]
                if package == "backport":
                    releases[package] = [
                        release("1.0", "2022-03-01"),
                        release("1.1", "2022-04-02"),
                    ]
                for position, (day, start, fixed) in enumerate(revisions):
                    sha = None
                    if start is not None:
                        sha = f"blob-{number}-{position}"
                        advisory = state(
                            advisory_id,
                            package,
                            start,
                            fixed,
                            withdrawn=day
                            if package == "withdrawn" and position == 1
                            else None,
                        )
                        blobs.append({"sha": sha, "advisory": advisory})
                    events.append({"id": advisory_id, "time": stamp(day), "blob": sha})
            for position, event in enumerate(
                sorted(events, key=lambda item: (item["time"], item["id"]))
            ):
                event["commit"] = f"commit-{position}"
            with gzip.open(data / "blobs.jsonl.gz", "wt", encoding="utf-8") as output:
                for item in blobs:
                    output.write(json.dumps(item) + "\n")
            with gzip.open(
                data / "history_events.jsonl.gz", "wt", encoding="utf-8"
            ) as output:
                for item in events:
                    output.write(json.dumps(item) + "\n")
            with gzip.open(
                data / "release_dates.json.gz", "wt", encoding="utf-8"
            ) as output:
                json.dump(releases, output)
            (data / "source_index.json").write_text(
                json.dumps(
                    {
                        "pins": {"github": "fixture"},
                        "pypi_at_pin": {"advisories": 7},
                        "frozen_sha256": {},
                    }
                ),
                encoding="utf-8",
            )
            (data / "release_dates_manifest.json").write_text(
                json.dumps(
                    {
                        "sha256": "fixture",
                        "known_empty_release_keys": 0,
                        "missing_projects": [],
                    }
                ),
                encoding="utf-8",
            )
            (data / "analysis_config.json").write_text(
                json.dumps(
                    {
                        "github_pin": "fixture",
                        "github_cutoff_timestamp": stamp("2022-04-30"),
                        "cohort_start": "2022-03-01T00:00:00+00:00",
                    }
                ),
                encoding="utf-8",
            )

            result = build(root, data)
            with gzip.open(
                data / "first_last_pairs.jsonl.gz", "rt", encoding="utf-8"
            ) as source:
                rows = {
                    item["package"]: item
                    for line in source
                    if (item := json.loads(line))
                }
            self.assertEqual(result["all"]["flipped_advisories"], 3)
            self.assertEqual(
                result["all"]["pair_outcomes"],
                {"missed": 1, "false_alarm": 1, "both": 1, "none": 3},
            )
            self.assertEqual(rows["withdrawn"]["status"], "withdrawn")
            self.assertEqual(rows["deleted"]["delete_readds"], 1)
            self.assertEqual(rows["backport"]["candidate_versions"], ["1.0"])
            self.assertTrue(rows["reverted"]["reverted_within_7_days"])


if __name__ == "__main__":
    unittest.main()
