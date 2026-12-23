import json
import tempfile
import unittest
from pathlib import Path

from tools.pin_sources import prepare


class PinSourcesTest(unittest.TestCase):
    def test_deletion_is_an_event_without_a_blob(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "g1/advisories/github-reviewed/2026/01/GHSA-1111-2222-3333"
            folder.mkdir(parents=True)
            (folder / "GHSA-1111-2222-3333.json").write_text(
                json.dumps(
                    {
                        "affected": [
                            {"package": {"ecosystem": "PyPI", "name": "Example_Pkg"}}
                        ]
                    }
                ),
                encoding="utf-8",
            )
            path = "advisories/github-reviewed/2026/01/GHSA-1111-2222-3333/GHSA-1111-2222-3333.json"
            zero = "0" * 40
            one = "1" * 40
            two = "2" * 40
            raw = root / "history.raw"
            raw.write_text(
                "C "
                + one
                + " 1\n\n"
                + f":000000 100644 {zero} {one} A\t{path}\n"
                + "C "
                + two
                + " 2\n\n"
                + f":100644 000000 {one} {zero} D\t{path}\n"
                + "C "
                + one
                + " 3\n\n"
                + f":000000 100644 {zero} {two} A\t{path}\n",
                encoding="utf-8",
            )
            prepare(raw, root / "g1", root / "scratch")
            result = json.loads((root / "scratch/prepare.json").read_text())
            self.assertEqual(result["pypi_at_pin"], {"advisories": 1, "packages": 1})
            self.assertEqual(
                result["pypi_history"], {"revisions": 2, "unique_blobs": 2}
            )
            events = (root / "scratch/events.jsonl").read_text().splitlines()
            self.assertEqual(len(events), 3)
            self.assertIsNone(json.loads(events[1])["blob"])


if __name__ == "__main__":
    unittest.main()
