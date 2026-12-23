import gzip
import tempfile
import unittest
from pathlib import Path

from frozen import content_sha256


class FrozenHashTest(unittest.TestCase):
    def test_hash_does_not_depend_on_the_compressor(self):
        rows = b"".join(b'{"id": %d}\n' % number for number in range(5000))
        with tempfile.TemporaryDirectory() as folder:
            fast, small = Path(folder, "fast.jsonl.gz"), Path(folder, "small.jsonl.gz")
            fast.write_bytes(gzip.compress(rows, 1, mtime=0))
            small.write_bytes(gzip.compress(rows, 9, mtime=0))
            self.assertNotEqual(fast.read_bytes(), small.read_bytes())
            self.assertEqual(content_sha256(fast), content_sha256(small))

    def test_hash_changes_with_the_data(self):
        with tempfile.TemporaryDirectory() as folder:
            first, second = Path(folder, "a.json"), Path(folder, "b.json")
            first.write_bytes(b"1")
            second.write_bytes(b"2")
            self.assertNotEqual(content_sha256(first), content_sha256(second))


if __name__ == "__main__":
    unittest.main()
