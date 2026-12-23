import gzip
import json
import subprocess
import sys
import unittest
from pathlib import Path


class FirstLastCountsTest(unittest.TestCase):
    def test_independent_pre_protocol_checkpoint(self):
        root = Path(__file__).resolve().parents[1]
        result = json.loads(
            (root / "data/first_last_counts.json").read_text(encoding="utf-8")
        )
        check = subprocess.run(
            [sys.executable, "-m", "tools.independent_headline"],
            cwd=root,
            text=True,
            capture_output=True,
            check=True,
        )
        independent = json.loads(check.stdout)
        for key, earlier in (
            ("flipped_advisories", 258),
            ("flipped_packages", 139),
            ("newer_flipped_advisories", 189),
        ):
            self.assertEqual(result[key], independent[key])
            self.assertLessEqual(abs(result[key] - earlier), 3)
        self.assertEqual(
            result["newer_pypi_advisories"], independent["newer_pypi_advisories"]
        )
        self.assertEqual(
            [item["id"] for item in result["invalid_bounds"]],
            independent["invalid_advisories"],
        )

    def test_invalid_rows_keep_first_range_time(self):
        root = Path(__file__).resolve().parents[1]
        with gzip.open(
            root / "data/first_last_pairs.jsonl.gz", "rt", encoding="utf-8"
        ) as source:
            invalid = [
                json.loads(line) for line in source if '"invalid_advisory"' in line
            ]
        self.assertTrue(invalid)
        self.assertTrue(all(isinstance(row.get("t0"), int) for row in invalid))


if __name__ == "__main__":
    unittest.main()
