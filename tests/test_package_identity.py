from pathlib import Path
import unittest


class PackageIdentityTest(unittest.TestCase):
    def test_pypi_name_rule_is_fixed(self):
        root = Path(__file__).resolve().parents[1]
        amendment = (root / "PROTOCOL-AMENDMENT-2026-12-23.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("replace each run of hyphen, underscore or dot", amendment)
        self.assertIn("before outcome analysis", amendment)


if __name__ == "__main__":
    unittest.main()
