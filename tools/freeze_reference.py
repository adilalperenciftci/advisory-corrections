import argparse
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath

ROOT = Path(__file__).resolve().parents[1]
FROZEN = ROOT / "data/reference_snapshots.jsonl.gz"
INDEX = ROOT / "data/reference_snapshots.json"


def frozen_hash() -> str:
    return hashlib.sha256(FROZEN.read_bytes()).hexdigest()


def freeze() -> None:
    old = sorted((ROOT / "g0").rglob("*.json"))
    new = {path.stem: path for path in (ROOT / "g1").rglob("*.json")}
    counts = {"g0": 0, "g1": 0}
    with (
        FROZEN.open("wb") as packed,
        gzip.GzipFile(filename="", fileobj=packed, mode="wb", mtime=0) as out,
    ):
        for old_path in old:
            for name, path in (("g0", old_path), ("g1", new.get(old_path.stem))):
                if path is None:
                    continue
                record = {
                    "snapshot": name,
                    "path": path.relative_to(ROOT / name).as_posix(),
                    "advisory": json.loads(path.read_text(encoding="utf-8")),
                }
                out.write(
                    (
                        json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n"
                    ).encode()
                )
                counts[name] += 1
    INDEX.write_text(
        json.dumps(
            {"sha256": frozen_hash(), "records": counts}, sort_keys=True, indent=2
        )
        + "\n",
        encoding="utf-8",
    )
    print(INDEX.read_text(encoding="utf-8"), end="")


def unpack(destination: Path) -> None:
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    if frozen_hash() != index["sha256"]:
        raise ValueError("reference snapshot hash mismatch")
    counts = {"g0": 0, "g1": 0}
    with gzip.open(FROZEN, "rt", encoding="utf-8") as data:
        for line in data:
            record = json.loads(line)
            name, relative = record["snapshot"], record["path"]
            path = PurePosixPath(relative)
            if (
                name not in counts
                or path.is_absolute()
                or PureWindowsPath(relative).is_absolute()
                or "\\" in relative
                or ".." in path.parts
                or not relative.startswith("advisories/github-reviewed/")
            ):
                raise ValueError(f"unsafe snapshot path: {relative}")
            target = destination / name / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                json.dumps(record["advisory"], sort_keys=True) + "\n", encoding="utf-8"
            )
            counts[name] += 1
    if counts != index["records"]:
        raise ValueError("reference snapshot count mismatch")
    print(json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("freeze")
    rebuild = sub.add_parser("unpack")
    rebuild.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.mode == "freeze":
        freeze()
    else:
        unpack(args.destination)
