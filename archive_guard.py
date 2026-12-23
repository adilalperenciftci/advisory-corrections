import ntpath
import stat
import tarfile
import zipfile


def check_name(name):
    normalized = name.replace("\\", "/")
    if (
        not normalized
        or "\0" in normalized
        or normalized.startswith("/")
        or ntpath.splitdrive(normalized)[0]
        or ".." in normalized.split("/")
    ):
        raise ValueError(f"unsafe archive entry: {name}")


def check_tar(archive):
    for member in archive.getmembers():
        try:
            check_name(member.name)
        except ValueError as error:
            raise tarfile.TarError(str(error)) from error
        if not (member.isfile() or member.isdir()):
            raise tarfile.TarError(f"archive link or special entry: {member.name}")


def check_zip(archive):
    for member in archive.infolist():
        try:
            check_name(member.filename)
        except ValueError as error:
            raise zipfile.BadZipFile(str(error)) from error
        if member.create_system == 3:
            mode = stat.S_IFMT(member.external_attr >> 16)
            if mode not in (0, stat.S_IFREG, stat.S_IFDIR):
                raise zipfile.BadZipFile(
                    f"archive link or special entry: {member.filename}"
                )


def install():
    if getattr(tarfile.open, "_archive_guard", False):
        return
    original_tar = tarfile.open
    original_zip = zipfile.ZipFile

    def guarded_tar(*args, **kwargs):
        archive = original_tar(*args, **kwargs)
        try:
            check_tar(archive)
        except Exception:
            archive.close()
            raise
        return archive

    class GuardedZipFile(original_zip):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            try:
                check_zip(self)
            except Exception:
                self.close()
                raise

    guarded_tar._archive_guard = True
    tarfile.open = guarded_tar
    zipfile.ZipFile = GuardedZipFile
