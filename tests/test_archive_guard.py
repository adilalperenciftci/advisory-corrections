import io
import stat
import tarfile
import unittest
import zipfile

from archive_guard import check_name, check_tar, check_zip


class ArchiveGuardTest(unittest.TestCase):
    def test_refuses_absolute_and_parent_paths(self):
        for name in ("/tmp/x", "../x", "a/../x", "C:\\tmp\\x", "\\\\host\\share\\x"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                check_name(name)
        check_name("package/src/example.py")

    def test_refuses_tar_link_before_member_read(self):
        raw = io.BytesIO()
        with tarfile.open(fileobj=raw, mode="w") as archive:
            link = tarfile.TarInfo("package/link.py")
            link.type = tarfile.SYMTYPE
            link.linkname = "elsewhere.py"
            archive.addfile(link)
        with (
            tarfile.open(fileobj=io.BytesIO(raw.getvalue()), mode="r:*") as archive,
            self.assertRaises(tarfile.TarError),
        ):
            check_tar(archive)

    def test_refuses_zip_link_before_member_read(self):
        raw = io.BytesIO()
        info = zipfile.ZipInfo("package/link.py")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        with zipfile.ZipFile(raw, mode="w") as archive:
            archive.writestr(info, "elsewhere.py")
        with (
            zipfile.ZipFile(io.BytesIO(raw.getvalue())) as archive,
            self.assertRaises(zipfile.BadZipFile),
        ):
            check_zip(archive)

    def test_accepts_regular_entries(self):
        tar = io.BytesIO()
        with tarfile.open(fileobj=tar, mode="w") as archive:
            info = tarfile.TarInfo("package/src/example.py")
            payload = b"pass\n"
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))
        with tarfile.open(fileobj=io.BytesIO(tar.getvalue()), mode="r:*") as archive:
            check_tar(archive)
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, mode="w") as archive:
            archive.writestr("package/src/example.py", "pass\n")
        with zipfile.ZipFile(io.BytesIO(raw.getvalue())) as archive:
            check_zip(archive)


if __name__ == "__main__":
    unittest.main()
