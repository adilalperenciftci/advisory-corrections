import json
import re
import unittest
from pathlib import Path


class LiteratureLimitsTest(unittest.TestCase):
    def test_readme_names_all_limits_and_sources(self):
        root = Path(__file__).resolve().parents[1]
        literature = json.loads(
            (root / "data/literature.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            {item["arxiv_id"] for item in literature},
            {"2604.21111", "2602.06009", "2612.06042"},
        )
        for item in literature:
            self.assertRegex(item["pdf_sha256"], re.compile(r"^[0-9a-f]{64}$"))
            self.assertTrue(item["measured"])
            self.assertTrue(item["comparison"])

        readme = (root / "README.md").read_text(encoding="utf-8")
        for arxiv_id in ("2604.21111", "2602.06009", "2612.06042"):
            self.assertIn(f"https://arxiv.org/abs/{arxiv_id}", readme)
        for claim in (
            "https://doi.org/10.1016/j.cose.2026.105277",
            "30 of 4,130",
            "lower bound",
            "different source lines",
            "still be vulnerable",
            "Popular packages",
            "fix-side changes with a linked fix commit",
            "single GitHub-reviewed database",
        ):
            self.assertIn(claim, readme)


if __name__ == "__main__":
    unittest.main()
