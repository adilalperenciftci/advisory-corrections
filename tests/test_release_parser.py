import unittest

from tools.fetch_releases import extract_releases


class ReleaseParserTest(unittest.TestCase):
    def test_uses_earliest_file_and_records_yank_status(self):
        source = {
            "releases": {
                "1.0": [
                    {"upload_time_iso_8601": "2020-01-02T00:00:00Z", "yanked": True},
                    {
                        "upload_time_iso_8601": "2020-01-01T02:00:00+02:00",
                        "yanked": False,
                    },
                ],
                "0.9": [],
            }
        }
        releases, empty = extract_releases(source)
        self.assertEqual(empty, ["0.9"])
        self.assertEqual(
            releases,
            [
                {
                    "version": "1.0",
                    "first_upload": "2020-01-01T00:00:00Z",
                    "yanked": False,
                }
            ],
        )

    def test_missing_upload_time_is_an_error(self):
        with self.assertRaises(ValueError):
            extract_releases({"releases": {"1.0": [{"yanked": False}]}})


if __name__ == "__main__":
    unittest.main()
