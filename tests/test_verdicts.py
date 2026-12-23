import unittest

from packaging.version import Version

from study import InvalidBound, is_affected


def affected(events, *, listed=(), last=None):
    return {
        "package": {"ecosystem": "PyPI", "name": "example"},
        "ranges": [{"type": "ECOSYSTEM", "events": events}],
        "versions": list(listed),
        "database_specific": {"last_known_affected_version_range": last}
        if last
        else {},
    }


class VerdictTest(unittest.TestCase):
    def test_introduced_is_inclusive_and_fixed_is_exclusive(self):
        entry = affected([{"introduced": "1.0"}, {"fixed": "2.0"}])
        self.assertFalse(is_affected(entry, Version("0.9")))
        self.assertTrue(is_affected(entry, Version("1.0")))
        self.assertTrue(is_affected(entry, Version("1.9")))
        self.assertFalse(is_affected(entry, Version("2.0")))

    def test_last_affected_is_inclusive_and_limit_is_exclusive(self):
        last = affected([{"introduced": "0"}, {"last_affected": "1.5"}])
        limit = affected([{"introduced": "0"}, {"limit": "1.5"}])
        self.assertTrue(is_affected(last, Version("1.5")))
        self.assertFalse(is_affected(last, Version("1.6")))
        self.assertFalse(is_affected(limit, Version("1.5")))

    def test_last_known_bound_applies_to_open_range(self):
        entry = affected([{"introduced": "0"}], last="<= 1.5")
        self.assertTrue(is_affected(entry, Version("1.5")))
        self.assertFalse(is_affected(entry, Version("1.6")))

    def test_empty_fixed_event_uses_last_known_bound(self):
        entry = affected([{"introduced": "0"}, {"fixed": ""}], last="<= 1.5")
        self.assertTrue(is_affected(entry, Version("1.5")))
        self.assertFalse(is_affected(entry, Version("1.6")))

    def test_explicit_versions_are_affected(self):
        entry = affected([{"introduced": "2.0"}], listed=("1.1",))
        self.assertTrue(is_affected(entry, Version("1.1")))
        self.assertFalse(is_affected(entry, Version("1.2")))

    def test_invalid_bound_fails_closed(self):
        entry = affected([{"introduced": "0"}, {"fixed": "1.6.5ubuntu0.1"}])
        with self.assertRaises(InvalidBound) as caught:
            is_affected(entry, Version("1.0"))
        self.assertEqual(caught.exception.value, "1.6.5ubuntu0.1")


if __name__ == "__main__":
    unittest.main()
