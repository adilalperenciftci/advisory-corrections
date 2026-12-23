import argparse
import gzip
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

from tools.pin_sources import fetch_blobs

ROOT = Path(__file__).resolve().parents[1]
PIN = "34d86a00a1325e2fd8686c5223100b085027bc21"


def write_json(path, value):
    path.write_text(
        json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )


def prepare(source, scratch):
    scratch.mkdir(parents=True, exist_ok=True)
    index = json.loads((ROOT / "data/source_index.json").read_text(encoding="utf-8"))
    if index["pins"]["pypa"] != PIN:
        raise ValueError("PyPA pin mismatch")
    subprocess.run(
        ["git", "-C", str(source), "cat-file", "-e", PIN + "^{commit}"], check=True
    )
    pairs = ROOT / "data/first_last_pairs.jsonl.gz"
    with gzip.open(pairs, "rt", encoding="utf-8") as source_file:
        packages = {
            row["package"]
            for line in source_file
            if (row := json.loads(line))["status"] == "eligible"
            and row["outcome"] != "none"
        }
    raw = subprocess.run(
        ["git", "-C", str(source), "ls-tree", "-r", "--full-tree", "-z", PIN, "vulns"],
        capture_output=True,
        check=True,
    ).stdout
    selected = []
    for record in raw.split(b"\0"):
        if not record:
            continue
        header, path_bytes = record.split(b"\t", 1)
        mode, kind, sha = header.decode("ascii").split()
        path = path_bytes.decode("utf-8")
        parts = path.split("/")
        if (
            len(parts) != 3
            or parts[0] != "vulns"
            or not parts[2].endswith(".yaml")
            or not parts[1]
        ):
            continue
        if path.startswith("/") or ".." in parts:
            raise ValueError(f"unsafe PyPA path: {path}")
        if re.sub(r"[-_.]+", "-", parts[1]).lower() not in packages:
            continue
        if mode != "100644" or kind != "blob":
            raise ValueError(f"non-regular PyPA record: {path}")
        selected.append({"path": path, "sha": sha})
    selected.sort(key=lambda item: item["path"])
    ids = sorted({item["sha"] for item in selected})
    write_json(scratch / "selected.json", selected)
    (scratch / "blob_ids.txt").write_text("\n".join(ids) + "\n", encoding="ascii")
    print(
        json.dumps(
            {
                "flipped_packages": len(packages),
                "selected_records": len(selected),
                "unique_blobs": len(ids),
            },
            sort_keys=True,
        )
    )


def freeze(source, scratch, destination):
    destination.mkdir(parents=True, exist_ok=True)
    selected = json.loads((scratch / "selected.json").read_text(encoding="utf-8"))
    ids = (scratch / "blob_ids.txt").read_text(encoding="ascii").splitlines()
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1")
    with (scratch / "blob_ids.txt").open("rb") as input_file:
        process = subprocess.Popen(
            ["git", "-C", str(source), "cat-file", "--batch"],
            stdin=input_file,
            stdout=subprocess.PIPE,
            env=env,
        )
        blobs = {}
        for requested in ids:
            header = process.stdout.readline().decode("ascii").strip().split()
            if len(header) != 3 or header[0] != requested or header[1] != "blob":
                raise ValueError(f"missing PyPA blob: {requested}")
            size = int(header[2])
            payload = process.stdout.read(size)
            if len(payload) != size or process.stdout.read(1) != b"\n":
                raise ValueError(f"short PyPA blob: {requested}")
            actual = hashlib.sha1(
                b"blob " + str(size).encode() + b"\0" + payload
            ).hexdigest()
            if actual != requested:
                raise ValueError(f"PyPA blob hash mismatch: {requested}")
            blobs[requested] = payload.decode("utf-8")
        if process.wait() != 0:
            raise RuntimeError("PyPA cat-file failed")
    archive = destination / "pypa_records.jsonl.gz"
    with (
        archive.open("wb") as packed,
        gzip.GzipFile(filename="", fileobj=packed, mode="wb", mtime=0) as output,
    ):
        for item in selected:
            output.write(
                (
                    json.dumps(
                        {**item, "yaml": blobs[item["sha"]]},
                        sort_keys=True,
                        separators=(",", ":"),
                    )
                    + "\n"
                ).encode("utf-8")
            )
    index = {
        "source_pin": PIN,
        "selected_records": len(selected),
        "unique_blobs": len(ids),
        "selection_sha256": hashlib.sha256(
            (ROOT / "data/first_last_pairs.jsonl.gz").read_bytes()
        ).hexdigest(),
        "pypa_records_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
    }
    write_json(destination / "pypa_index.json", index)
    print(json.dumps(index, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("prepare", "fetch", "freeze"))
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--destination", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.source, args.scratch)
    elif args.command == "fetch":
        fetch_blobs(args.source, args.scratch, args.scratch / "fetch.log")
        print((args.scratch / "fetch.log").read_text(encoding="utf-8"))
    else:
        freeze(args.source, args.scratch, args.destination)
