import gzip
import hashlib
import json
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReleaseDatesTest(unittest.TestCase):
    def test_frozen_release_dates_match_manifest(self):
        manifest = json.loads(
            (ROOT / "data/release_dates_manifest.json").read_text(encoding="utf-8")
        )
        packed = ROOT / "data/release_dates.json.gz"
        self.assertEqual(
            hashlib.sha256(packed.read_bytes()).hexdigest(), manifest["sha256"]
        )
        with gzip.open(packed, "rt", encoding="utf-8") as source:
            projects = json.load(source)
        self.assertEqual(len(manifest["projects"]), 1609)
        self.assertEqual(manifest["project_count"], len(projects))
        self.assertEqual(set(projects), set(manifest["projects"]))
        self.assertEqual(
            manifest["source_pin"],
            json.loads((ROOT / "data/source_index.json").read_text(encoding="utf-8"))[
                "pins"
            ]["github"],
        )
        self.assertEqual(manifest["release_count"], sum(map(len, projects.values())))
        self.assertEqual(
            manifest["known_empty_release_keys"],
            sum(
                len(item["empty_release_keys"])
                for item in manifest["projects"].values()
            ),
        )
        for name, releases in projects.items():
            with self.subTest(name=name):
                self.assertEqual(name, name.lower())
                self.assertEqual(
                    len(releases), manifest["projects"][name]["release_count"]
                )
                for release in releases:
                    self.assertEqual(
                        set(release), {"version", "first_upload", "yanked"}
                    )
                    self.assertIsInstance(release["yanked"], bool)
                    self.assertTrue(release["first_upload"].endswith("Z"))
                    datetime.fromisoformat(release["first_upload"])


if __name__ == "__main__":
    unittest.main()
