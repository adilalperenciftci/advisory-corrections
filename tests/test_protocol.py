from pathlib import Path
import unittest


class ProtocolTest(unittest.TestCase):
    def test_protocol_is_fixed_before_results(self):
        text = (Path(__file__).resolve().parents[1] / "PROTOCOL.md").read_text(
            encoding="utf-8"
        )
        required = (
            "2aa26424b391f0b77b978c3f34e23236e675d928",
            "34d86a00a1325e2fd8686c5223100b085027bc21",
            "2022-03-01",
            "stable PEP 440",
            "first uploaded at or before t0",
            "last_known_affected_version_range",
            "withdrawn",
            "reverted within 7 days",
            "10 or more advisories",
            "bootstrap over packages",
            "competing event",
            "143 widened, 62 narrowed, 25 both, 89 unclear",
            "258 advisories in 139 packages",
            "189 of them",
            "above 100",
            "npm and Maven",
            "24 of 30",
            "fewer than 40",
            "fewer than 15",
            "fewer than 30",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)


if __name__ == "__main__":
    unittest.main()
