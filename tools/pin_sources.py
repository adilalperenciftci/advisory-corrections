import argparse
import gzip
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

GITHUB = "2aa26424b391f0b77b978c3f34e23236e675d928"
PYPA = "34d86a00a1325e2fd8686c5223100b085027bc21"


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )


def json_line(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as data:
        for chunk in iter(lambda: data.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def final_pypi(snapshot: Path) -> tuple[set[str], set[str]]:
    ids, packages = set(), set()
    for path in snapshot.rglob("*.json"):
        advisory = json.loads(path.read_text(encoding="utf-8"))
        names = {
            part["package"]["name"].lower()
            for part in advisory.get("affected") or []
            if part.get("package", {}).get("ecosystem") == "PyPI"
        }
        if names:
            ids.add(path.stem)
            packages.update(re.sub(r"[-_.]+", "-", name) for name in names)
    return ids, packages


def prepare(raw: Path, snapshot: Path, scratch: Path) -> None:
    scratch.mkdir(parents=True, exist_ok=True)
    ids, packages = final_pypi(snapshot)
    commits, changes, paths, revisions, blobs = 0, 0, set(), 0, set()
    events = scratch / "events.jsonl"
    with raw.open(encoding="utf-8") as history, events.open("wb") as selected:
        commit = timestamp = None
        for line in history:
            if line.startswith("C "):
                _, commit, timestamp = line.split()
                commits += 1
            elif line.startswith(":"):
                changes += 1
                meta, path = line[1:].rstrip("\n").split("\t", 1)
                fields = meta.split()
                blob, status = fields[3:5]
                paths.add(path)
                advisory_id = Path(path).stem
                if advisory_id in ids:
                    if commit is None:
                        raise ValueError(f"change without commit: {path}")
                    selected.write(
                        json_line(
                            {
                                "id": advisory_id,
                                "commit": commit,
                                "time": int(timestamp),
                                "status": status,
                                "blob": None if status == "D" else blob,
                            }
                        )
                    )
                    if status != "D":
                        revisions += 1
                        blobs.add(blob)
    with (scratch / "blob_ids.txt").open("w", encoding="ascii") as out:
        out.writelines(f"{blob}\n" for blob in sorted(blobs))
    write_json(
        scratch / "prepare.json",
        {
            "history": {
                "commits": commits,
                "file_changes": changes,
                "advisories": len(paths),
            },
            "pypi_at_pin": {"advisories": len(ids), "packages": len(packages)},
            "pypi_history": {"revisions": revisions, "unique_blobs": len(blobs)},
            "raw_log_sha256": digest(raw),
        },
    )
    print((scratch / "prepare.json").read_text(encoding="utf-8"), end="")


def fetch_blobs(source: Path, scratch: Path, log: Path) -> None:
    ids = (scratch / "blob_ids.txt").read_text(encoding="ascii").splitlines()
    with log.open("w", encoding="utf-8") as output:
        for offset in range(0, len(ids), 5000):
            batch = scratch / f"batch-{offset // 5000:02}.txt"
            batch.write_text(
                "\n".join(ids[offset : offset + 5000]) + "\n", encoding="ascii"
            )
            with batch.open("rb") as input_file:
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(source),
                        "-c",
                        "fetch.negotiationAlgorithm=noop",
                        "fetch",
                        "origin",
                        "--no-tags",
                        "--no-write-fetch-head",
                        "--recurse-submodules=no",
                        "--filter=blob:none",
                        "--stdin",
                    ],
                    stdin=input_file,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    check=True,
                )
            output.write(
                f"batch {offset // 5000}: {len(ids[offset : offset + 5000])} ids\n"
            )
            output.flush()


def freeze(source: Path, scratch: Path, destination: Path, pypa: Path) -> None:
    subprocess.run(
        ["git", "-C", str(pypa), "cat-file", "-e", PYPA + "^{commit}"], check=True
    )
    destination.mkdir(parents=True, exist_ok=True)
    ids = (scratch / "blob_ids.txt").read_text(encoding="ascii").splitlines()
    with (scratch / "blob_ids.txt").open("rb") as input_file:
        env = dict(os.environ, GIT_NO_LAZY_FETCH="1")
        process = subprocess.Popen(
            ["git", "-C", str(source), "cat-file", "--batch"],
            stdin=input_file,
            stdout=subprocess.PIPE,
            env=env,
        )
        with (
            (destination / "blobs.jsonl.gz").open("wb") as packed,
            gzip.GzipFile(filename="", fileobj=packed, mode="wb", mtime=0) as out,
        ):
            for requested in ids:
                header = process.stdout.readline().decode("ascii").strip().split()
                if len(header) != 3 or header[0] != requested or header[1] != "blob":
                    raise ValueError(f"missing or wrong blob: {requested}, {header}")
                size = int(header[2])
                data = process.stdout.read(size)
                if len(data) != size or process.stdout.read(1) != b"\n":
                    raise ValueError(f"short blob: {requested}")
                actual = hashlib.sha1(
                    b"blob " + str(size).encode() + b"\0" + data
                ).hexdigest()
                if actual != requested:
                    raise ValueError(f"blob hash mismatch: {requested}")
                out.write(json_line({"sha": requested, "advisory": json.loads(data)}))
        if process.wait() != 0:
            raise RuntimeError("cat-file failed")
    with (
        (scratch / "events.jsonl").open("rb") as raw,
        (destination / "history_events.jsonl.gz").open("wb") as packed,
        gzip.GzipFile(filename="", fileobj=packed, mode="wb", mtime=0) as out,
    ):
        for chunk in iter(lambda: raw.read(1024 * 1024), b""):
            out.write(chunk)
    index = json.loads((scratch / "prepare.json").read_text(encoding="utf-8"))
    index["pins"] = {"github": GITHUB, "pypa": PYPA}
    index["pypi_history"]["verified_blobs"] = len(ids)
    index["frozen_sha256"] = {
        name: digest(destination / name)
        for name in ("blobs.jsonl.gz", "history_events.jsonl.gz")
    }
    write_json(destination / "source_index.json", index)
    print((destination / "source_index.json").read_text(encoding="utf-8"), end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="mode", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("raw", type=Path)
    prep.add_argument("snapshot", type=Path)
    prep.add_argument("scratch", type=Path)
    fetch = sub.add_parser("fetch")
    fetch.add_argument("source", type=Path)
    fetch.add_argument("scratch", type=Path)
    fetch.add_argument("log", type=Path)
    finish = sub.add_parser("freeze")
    finish.add_argument("source", type=Path)
    finish.add_argument("scratch", type=Path)
    finish.add_argument("destination", type=Path)
    finish.add_argument("pypa", type=Path)
    args = parser.parse_args()
    if args.mode == "prepare":
        prepare(args.raw, args.snapshot, args.scratch)
    elif args.mode == "fetch":
        fetch_blobs(args.source, args.scratch, args.log)
    else:
        freeze(args.source, args.scratch, args.destination, args.pypa)
