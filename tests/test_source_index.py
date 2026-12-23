import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SourceIndexTest(unittest.TestCase):
    def test_pins_and_history_counts(self):
        index = json.loads(
            (ROOT / "data/source_index.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            index["pins"],
            {
                "github": "2aa26424b391f0b77b978c3f34e23236e675d928",
                "pypa": "34d86a00a1325e2fd8686c5223100b085027bc21",
            },
        )
        self.assertEqual(
            index["history"],
            {"commits": 35708, "file_changes": 145180, "advisories": 38846},
        )
        self.assertEqual(index["pypi_at_pin"], {"advisories": 7111, "packages": 1609})
        self.assertEqual(
            index["pypi_history"],
            {"revisions": 23975, "unique_blobs": 22434, "verified_blobs": 22434},
        )
        for name, expected in index["frozen_sha256"].items():
            with self.subTest(name=name):
                self.assertEqual(
                    hashlib.sha256((ROOT / "data" / name).read_bytes()).hexdigest(),
                    expected,
                )


if __name__ == "__main__":
    unittest.main()
