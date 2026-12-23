import argparse
from pathlib import Path, PurePosixPath, PureWindowsPath
import subprocess
import tarfile
import tempfile


def materialize(source: Path, ref: str, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch:
        archive = Path(scratch) / "snapshot.tar"
        with archive.open("wb") as out:
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(source),
                    "archive",
                    ref,
                    "advisories/github-reviewed",
                ],
                stdout=out,
                check=True,
            )
        with tarfile.open(archive) as data:
            for member in data:
                name = member.name.replace("\\", "/")
                path = PurePosixPath(name)
                if (
                    path.is_absolute()
                    or PureWindowsPath(member.name).is_absolute()
                    or ".." in path.parts
                    or not (member.isfile() or member.isdir())
                ):
                    raise ValueError(f"unsafe archive entry: {member.name}")
            data.extractall(destination, filter="data")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("ref")
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    materialize(args.source, args.ref, args.destination)
