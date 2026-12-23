import argparse
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from packaging.version import InvalidVersion, Version

from study import InvalidBound, canonical_name, compare_pair, package_parts

ROOT = Path(__file__).resolve().parents[1]


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_inputs(root: Path) -> tuple[dict, dict, dict]:
    data = root / "data"
    blobs = {}
    with gzip.open(data / "blobs.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            record = json.loads(line)
            blobs[record["sha"]] = record["advisory"]
    histories = defaultdict(list)
    pending = {}
    current_commit = None

    def flush() -> None:
        for advisory_id, event in pending.items():
            sha = event["blob"]
            histories[advisory_id].append(
                {
                    "commit": event["commit"],
                    "time": event["time"],
                    "advisory": blobs[sha] if sha else None,
                }
            )
        pending.clear()

    with gzip.open(data / "history_events.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            event = json.loads(line)
            if current_commit is not None and event["commit"] != current_commit:
                flush()
            current_commit = event["commit"]
            previous = pending.get(event["id"])
            if previous is None or event["blob"] is not None:
                pending[event["id"]] = event
    flush()
    with gzip.open(data / "release_dates.json.gz", "rt", encoding="utf-8") as source:
        releases = json.load(source)
    return blobs, histories, releases


def pypi_names(advisory: dict) -> set[str]:
    return {
        canonical_name(part["package"]["name"])
        for part in advisory.get("affected") or []
        if part.get("package", {}).get("ecosystem") == "PyPI"
    }


def advisory_outcomes(rows: list[dict]) -> dict[str, str]:
    flags = defaultdict(set)
    for row in rows:
        if row["outcome"] in ("missed", "both"):
            flags[row["id"]].add("missed")
        if row["outcome"] in ("false_alarm", "both"):
            flags[row["id"]].add("false_alarm")
        flags[row["id"]]
    return {
        advisory_id: (
            "both" if len(kinds) == 2 else next(iter(kinds)) if kinds else "none"
        )
        for advisory_id, kinds in flags.items()
    }


def summarize(rows: list[dict]) -> dict:
    outcomes = advisory_outcomes(rows)
    flipped = {advisory_id for advisory_id, kind in outcomes.items() if kind != "none"}
    packages = {row["package"] for row in rows if row["outcome"] != "none"}
    return {
        "pairs": len(rows),
        "advisories": len(outcomes),
        "flipped_pairs": sum(row["outcome"] != "none" for row in rows),
        "flipped_advisories": len(flipped),
        "flipped_packages": len(packages),
        "pair_outcomes": dict(Counter(row["outcome"] for row in rows)),
        "advisory_outcomes": dict(Counter(outcomes.values())),
    }


def build(root: Path, output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    source_index = read_json(root / "data/source_index.json")
    release_manifest = read_json(root / "data/release_dates_manifest.json")
    config = read_json(root / "data/analysis_config.json")
    if config["github_pin"] != source_index["pins"]["github"]:
        raise ValueError("analysis cutoff pin mismatch")
    _, histories, releases = load_inputs(root)
    if len(histories) != source_index["pypi_at_pin"]["advisories"]:
        raise ValueError("advisory history count mismatch")

    rows = []
    invalid = defaultdict(set)
    added, removed = set(), set()
    for advisory_id, history in sorted(histories.items()):
        present = [
            revision["advisory"]
            for revision in history
            if revision["advisory"] is not None
        ]
        if not present:
            raise ValueError(f"no advisory state: {advisory_id}")
        first_names = pypi_names(present[0])
        final_names = pypi_names(present[-1])
        all_names = set().union(*(pypi_names(state) for state in present))
        added.update((advisory_id, name) for name in final_names - first_names)
        removed.update((advisory_id, name) for name in all_names - final_names)
        for name in sorted(final_names):
            try:
                row = compare_pair(history, releases.get(name, []), name)
            except InvalidBound as error:
                invalid[advisory_id].add(error.value)
                first = next(
                    revision
                    for revision in history
                    if revision["advisory"]
                    and any(
                        part.get("ranges")
                        for part in package_parts(revision["advisory"], name)
                    )
                )
                row = {
                    "id": advisory_id,
                    "package": name,
                    "status": "invalid_bound",
                    "bound": error.value,
                    "t0": first["time"],
                    "first_commit": first["commit"],
                }
            row.setdefault("id", advisory_id)
            rows.append(row)
    for row in rows:
        if row["id"] in invalid:
            row["status"] = "invalid_advisory"

    eligible = [row for row in rows if row["status"] == "eligible"]
    changes = defaultdict(set)
    for row in eligible:
        for event in row["changes"]:
            changes[event["commit"]].add(row["id"])
    bulk = {commit: len(ids) for commit, ids in changes.items() if len(ids) >= 10}
    for row in eligible:
        row["bulk_dependent"] = any(
            value["commit"] in bulk for value in row["lasting"].values()
        )
    no_bulk = [row for row in eligible if not row["bulk_dependent"]]
    full = summarize(eligible)
    filtered = summarize(no_bulk)
    cohort_start = int(datetime.fromisoformat(config["cohort_start"]).timestamp())
    newer = [row for row in rows if row.get("t0", 0) >= cohort_start]
    newer_eligible = [row for row in eligible if row["t0"] >= cohort_start]
    newer_flipped = {row["id"] for row in newer_eligible if row["outcome"] != "none"}

    missing_versions = set()
    invalid_release_names = set()
    for name, items in releases.items():
        for item in items:
            try:
                Version(item["version"])
            except InvalidVersion:
                invalid_release_names.add((name, item["version"]))
    for advisory_id, history in histories.items():
        final = next(
            item["advisory"]
            for item in reversed(history)
            if item["advisory"] is not None
        )
        for part in final.get("affected") or []:
            if part.get("package", {}).get("ecosystem") != "PyPI":
                continue
            name = canonical_name(part["package"]["name"])
            available = {item["version"] for item in releases.get(name, [])}
            missing_versions.update(
                (advisory_id, name, version)
                for version in part.get("versions") or []
                if version not in available
            )

    result = {
        "source_pin": config["github_pin"],
        "cutoff_timestamp": config["github_cutoff_timestamp"],
        "cohort_start": config["cohort_start"],
        "input_sha256": {
            **source_index["frozen_sha256"],
            "release_dates.json.gz": release_manifest["sha256"],
        },
        "final_pypi_advisories": len(histories),
        "final_pypi_pairs": len(rows),
        "newer_pypi_advisories": len({row["id"] for row in newer}),
        "newer_eligible_advisories": len({row["id"] for row in newer_eligible}),
        "flipped_advisories": full["flipped_advisories"],
        "flipped_packages": full["flipped_packages"],
        "newer_flipped_advisories": len(newer_flipped),
        "all": full,
        "without_bulk": filtered,
        "bulk_commits": dict(sorted(bulk.items())),
        "status_counts": dict(Counter(row["status"] for row in rows)),
        "invalid_bounds": [
            {"id": advisory_id, "bounds": sorted(values)}
            for advisory_id, values in sorted(invalid.items())
        ],
        "whole_package_added_pairs": len(added),
        "whole_package_removed_pairs": len(removed),
        "reverted_within_7_days_pairs": sum(
            row["reverted_within_7_days"] for row in eligible
        ),
        "delete_readd_pairs": sum(row["delete_readds"] > 0 for row in eligible),
        "missing_explicit_release_versions": len(missing_versions),
        "invalid_release_names": len(invalid_release_names),
        "known_empty_release_keys": release_manifest["known_empty_release_keys"],
        "missing_projects": len(release_manifest["missing_projects"]),
    }
    pairs_file = output / "first_last_pairs.jsonl.gz"
    with (
        pairs_file.open("wb") as packed,
        gzip.GzipFile(filename="", fileobj=packed, mode="wb", mtime=0) as data,
    ):
        for row in sorted(rows, key=lambda item: (item["id"], item["package"])):
            data.write(
                (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()
            )
    result["pairs_sha256"] = hashlib.sha256(pairs_file.read_bytes()).hexdigest()
    (output / "first_last_counts.json").write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    result = build(args.root, args.output)
    print(
        json.dumps(
            {
                key: value
                for key, value in result.items()
                if key not in ("bulk_commits", "invalid_bounds", "input_sha256")
            },
            sort_keys=True,
        )
    )
