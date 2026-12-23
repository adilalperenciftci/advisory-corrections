import unittest
from pathlib import Path


class HeadlineDefinitionTest(unittest.TestCase):
    def test_advisory_level_headline_is_fixed(self):
        root = Path(__file__).resolve().parents[1]
        text = (root / "PROTOCOL-AMENDMENT-2026-12-23-HEADLINE.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("unique advisory IDs", text)
        self.assertIn("lexicographically first eligible project", text)
        self.assertIn("before verdict calculation", text)


if __name__ == "__main__":
    unittest.main()
