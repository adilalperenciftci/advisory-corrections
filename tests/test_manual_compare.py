import json
import tempfile
import unittest
from pathlib import Path

from manual_compare import compare


class ManualCompareTest(unittest.TestCase):
    def test_writes_only_comparison_and_keeps_unresolved_separate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "study"
            out = Path(temp) / "out"
            (root / "data").mkdir(parents=True)
            (root / "results").mkdir()
            out.mkdir()
            (root / "data/a8_review_manifest.json").write_text(
                json.dumps(
                    {
                        "blind_evidence_sha256": "abc",
                        "manual_seed": 8,
                        "manual_order": ["A|one", "B|two"],
                    }
                ),
                encoding="utf-8",
            )
            (root / "results/a8_reviewed.json").write_text(
                json.dumps(
                    {
                        "sample": {
                            "cases": [
                                {"id": "A", "package": "one", "answer": "safe"},
                                {"id": "B", "package": "two", "answer": "affected"},
                            ]
                        },
                    }
                ),
                encoding="utf-8",
            )
            answers = Path(temp) / "manual-answers.json"
            answers.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "sample_sha256": "abc",
                        "manual_seed": 8,
                        "answers": [
                            {
                                "id": "A",
                                "package": "one",
                                "choice": "fix_in_release",
                                "note": "seen",
                            },
                            {
                                "id": "B",
                                "package": "two",
                                "choice": "cannot_tell",
                                "note": "",
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            compare(root, answers, out)
            self.assertEqual(
                [path.name for path in out.iterdir()], ["manual-comparison.md"]
            )
            content = (out / "manual-comparison.md").read_text(encoding="utf-8")
            self.assertIn("Agreement: 1", content)
            self.assertIn("Unresolved: 1", content)

    def test_rejects_answers_from_another_sample(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "study"
            out = Path(temp) / "out"
            (root / "data").mkdir(parents=True)
            (root / "results").mkdir()
            out.mkdir()
            (root / "data/a8_review_manifest.json").write_text(
                json.dumps(
                    {
                        "blind_evidence_sha256": "abc",
                        "manual_seed": 8,
                        "manual_order": ["A|one"],
                    }
                ),
                encoding="utf-8",
            )
            answers = Path(temp) / "manual-answers.json"
            answers.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "sample_sha256": "other",
                        "manual_seed": 8,
                        "answers": [],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                compare(root, answers, out)
            self.assertEqual(list(out.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
