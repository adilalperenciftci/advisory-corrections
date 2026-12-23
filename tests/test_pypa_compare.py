import unittest

from pypa_compare import classify_record, find_matches


def source(aliases=()):
    return {"id": "GHSA-1111-2222-3333", "aliases": list(aliases)}


def record(record_id, aliases, introduced, package="Example_Pkg"):
    return {
        "path": f"vulns/{package}/{record_id}.yaml",
        "sha": record_id,
        "advisory": {
            "id": record_id,
            "aliases": list(aliases),
            "affected": [
                {
                    "package": {"ecosystem": "PyPI", "name": package},
                    "ranges": [
                        {
                            "type": "ECOSYSTEM",
                            "events": [{"introduced": introduced}],
                        }
                    ],
                }
            ],
        },
    }


def flip(version="1.0", first=False, later=True):
    return {"version": version, "first": first, "later": later}


class PyPAMatchTest(unittest.TestCase):
    def test_direct_ghsa_alias_precedes_shared_cve(self):
        rows = [
            record("PYSEC-direct", ["GHSA-1111-2222-3333"], "0"),
            record("PYSEC-cve", ["CVE-2022-1234"], "0"),
            record("PYSEC-other", ["GHSA-1111-2222-3333"], "0", "other"),
        ]
        matches = find_matches(source(["CVE-2022-1234"]), "example-pkg", rows)
        self.assertEqual([item["advisory"]["id"] for item in matches], ["PYSEC-direct"])

    def test_shared_cve_is_used_without_direct_alias(self):
        rows = [record("PYSEC-cve", ["CVE-2022-1234"], "0")]
        matches = find_matches(source(["CVE-2022-1234"]), "example-pkg", rows)
        self.assertEqual(len(matches), 1)

    def test_flipped_release_agrees_with_first_or_later(self):
        later = record("PYSEC-later", ["GHSA-1111-2222-3333"], "0")
        first = record("PYSEC-first", ["GHSA-1111-2222-3333"], "2.0")
        self.assertEqual(
            classify_record([flip()], "example-pkg", later)["class"], "later"
        )
        self.assertEqual(
            classify_record([flip()], "example-pkg", first)["class"], "first"
        )

    def test_mixed_directions_and_invalid_bound(self):
        both = record("PYSEC-both", ["GHSA-1111-2222-3333"], "0")
        flips = [flip("1.0"), flip("2.0", first=True, later=False)]
        self.assertEqual(classify_record(flips, "example-pkg", both)["class"], "both")
        invalid = record("PYSEC-invalid", ["GHSA-1111-2222-3333"], "1.6ubuntu0")
        self.assertEqual(
            classify_record([flip()], "example-pkg", invalid)["class"], "unusable"
        )


if __name__ == "__main__":
    unittest.main()
