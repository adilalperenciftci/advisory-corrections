import argparse
import gzip
import hashlib
import json
import sys
import tarfile
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlparse

from packaging.version import Version

import check
from code_cases import summarize_case_results

ROOT = Path(__file__).resolve().parents[1]
PROGRESS = ROOT.parent / "a8-case-progress.jsonl"


def load_candidates(root):
    index = json.loads(
        (root / "data/a8_candidate_index.json").read_text(encoding="utf-8")
    )
    path = root / "data/a8_candidates.jsonl.gz"
    if hashlib.sha256(path.read_bytes()).hexdigest() != index["candidates_sha256"]:
        raise ValueError("code candidate hash mismatch")
    if (
        hashlib.sha256((root / "check.py").read_bytes()).hexdigest()
        != index["check_sha256"]
    ):
        raise ValueError("fixed code instrument hash mismatch")
    with gzip.open(path, "rt", encoding="utf-8") as source:
        candidates = [json.loads(line) for line in source]
    if len(candidates) != index["pairs"]:
        raise ValueError("code candidate count mismatch")
    for item in candidates:
        vs = [
            (Version(name), name, existed, first, later)
            for name, existed, first, later in item["vs"]
        ]
        picked = check.pick(vs)
        if item["status"] == "no_boundary_control" and picked is not None:
            raise ValueError(f"unexpected boundary: {item['id']}")
        if item["status"] != "no_boundary_control" and (
            picked is None
            or list(picked)
            != [
                item.get("pick", {}).get("flipped", picked[0]),
                item.get("pick", {}).get("control", picked[1]),
                item.get("pick", {}).get("expect", picked[2]),
            ]
        ):
            raise ValueError(f"changed fixed selection: {item['id']}")
        for files in item.get("releases", {}).values():
            for file in files:
                if urlparse(file["url"]).hostname != "files.pythonhosted.org":
                    raise ValueError(f"unexpected release host: {item['id']}")
    return candidates, index


def execute_one(item, candidate_sha):
    try:
        answer, evidence = check.case(
            item["refs"],
            item["releases"],
            item["pick"]["flipped"],
            item["pick"]["control"],
            item["pick"]["expect"],
        )
        error = None
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as caught:
        answer, evidence = None, []
        error = f"{type(caught).__name__}: {caught}"
    return {
        "id": item["id"],
        "package": item["package"],
        "candidate_sha256": candidate_sha,
        "answer": answer,
        "evidence": evidence,
        "error": error,
    }


def freeze_progress(progress, candidates, index, destination):
    recorded = {}
    if progress.exists():
        for line in progress.read_text(encoding="utf-8").splitlines():
            item = json.loads(line)
            if item["candidate_sha256"] != index["candidates_sha256"]:
                raise ValueError("stale case progress")
            recorded[item["id"], item["package"]] = item
    selected = [item for item in candidates if item["status"] == "selected"]
    if len(recorded) != len(selected):
        return recorded, selected
    with (
        destination.open("wb") as packed,
        gzip.GzipFile(filename="", fileobj=packed, mode="wb", mtime=0) as output,
    ):
        for key in sorted(recorded):
            output.write(
                (
                    json.dumps(recorded[key], sort_keys=True, separators=(",", ":"))
                    + "\n"
                ).encode()
            )
    return recorded, selected


def run_online(root, progress):
    calibration = json.loads(
        (root / "results/a8_calibration.json").read_text(encoding="utf-8")
    )
    if not calibration["usable_at_90_percent"]:
        raise ValueError("calibration did not reach both accuracy thresholds")
    if not getattr(tarfile.open, "_archive_guard", False):
        raise ValueError("tar archive guard is inactive")
    if zipfile.ZipFile.__name__ != "GuardedZipFile":
        raise ValueError("zip archive guard is inactive")
    candidates, index = load_candidates(root)
    destination = root / "data/a8_case_evidence.jsonl.gz"
    recorded, selected = freeze_progress(progress, candidates, index, destination)
    remaining = [
        item for item in selected if (item["id"], item["package"]) not in recorded
    ]
    progress.parent.mkdir(parents=True, exist_ok=True)
    with progress.open("a", encoding="utf-8") as output, ThreadPoolExecutor(6) as pool:
        futures = {
            pool.submit(execute_one, item, index["candidates_sha256"]): item
            for item in remaining
        }
        for future in as_completed(futures):
            item = future.result()
            key = (item["id"], item["package"])
            recorded[key] = item
            output.write(json.dumps(item, sort_keys=True) + "\n")
            output.flush()
            print(
                f"{len(recorded)}/{len(selected)} {item['id']} {item['package']} {item['answer'] or 'no answer'}",
                file=sys.stderr,
                flush=True,
            )
    if len(recorded) != len(selected):
        raise ValueError("case run incomplete")
    freeze_progress(progress, candidates, index, destination)
    return build_offline(root)


def build_offline(root):
    candidates, index = load_candidates(root)
    evidence_file = root / "data/a8_case_evidence.jsonl.gz"
    with gzip.open(evidence_file, "rt", encoding="utf-8") as source:
        evidence = [json.loads(line) for line in source]
    result = summarize_case_results(candidates, evidence)
    if result["selected_pairs"] != index["counts"]["selected"]:
        raise ValueError("selected pair count mismatch")
    if result["selected_packages"] != index["selected_packages"]:
        raise ValueError("selected package count mismatch")
    result.update(
        {
            "all_flipped_pairs": index["pairs"],
            "selection_counts": index["counts"],
            "unlinked_pairs": index["unlinked_pairs"],
            "candidate_sha256": index["candidates_sha256"],
            "evidence_sha256": hashlib.sha256(evidence_file.read_bytes()).hexdigest(),
            "check_sha256": index["check_sha256"],
            "calibration_sha256": hashlib.sha256(
                (root / "results/a8_calibration.json").read_bytes()
            ).hexdigest(),
        }
    )
    output = root / "results/a8_cases.json"
    output.write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "selected_pairs": result["selected_pairs"],
                "selected_packages": result["selected_packages"],
                "answered_pairs": result["answered_pairs"],
                "answered_packages": result["answered_packages"],
                "classes": result["classes"],
            },
            sort_keys=True,
        )
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("online", "offline"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--progress", type=Path, default=PROGRESS)
    args = parser.parse_args()
    if args.mode == "online":
        run_online(args.root, args.progress)
    else:
        build_offline(args.root)
