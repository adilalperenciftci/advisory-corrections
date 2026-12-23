import hashlib
import json
import unittest
from pathlib import Path


class ReferenceReaderTest(unittest.TestCase):
    def test_independent_reader_matches_reference(self):
        root = Path(__file__).resolve().parents[1]
        result = json.loads(
            (root / "data/reference_counts.json").read_text(encoding="utf-8")
        )
        expected = {
            "eligible": 15372,
            "changed": 978,
            "pypi": 2255,
            "pypi_changed": 319,
        }
        self.assertEqual(result["reference"], expected)
        self.assertEqual(result["independent"], expected)
        frozen = json.loads(
            (root / "data/reference_snapshots.json").read_text(encoding="utf-8")
        )
        actual = hashlib.sha256(
            (root / "data/reference_snapshots.jsonl.gz").read_bytes()
        ).hexdigest()
        self.assertEqual(actual, frozen["sha256"])


if __name__ == "__main__":
    unittest.main()
