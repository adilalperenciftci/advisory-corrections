import hashlib
import unittest
from pathlib import Path

EXPECTED = "c781845f10c3c4a5295094bc56bc4dc457ce19ed071945dec9b7da1e11aa6690"


class InstrumentTest(unittest.TestCase):
    def test_fixed_instrument_bytes(self):
        path = Path(__file__).resolve().parents[1] / "check.py"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), EXPECTED)


if __name__ == "__main__":
    unittest.main()
