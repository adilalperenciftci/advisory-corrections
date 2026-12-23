import gzip
import hashlib
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def audit_rows(rows):
    eligible = [row for row in rows if row["status"] == "eligible"]
    all_ids = {row["id"] for row in eligible}
    flipped = [row for row in eligible if row["outcome"] != "none"]
    flipped_ids = {row["id"] for row in flipped}
    by_project = defaultdict(set)
    by_commit = defaultdict(set)
    for row in flipped:
        by_project[row["package"]].add(row["id"])
    for row in eligible:
        for change in row["changes"]:
            by_commit[change["commit"]].add(row["id"])
    leaders = sorted(by_project, key=lambda name: (-len(by_project[name]), name))
    top = leaders[0] if leaders else None
    without_top = [row for row in eligible if row["package"] != top]
    remaining_ids = {row["id"] for row in without_top}
    remaining_flips = {row["id"] for row in without_top if row["outcome"] != "none"}
    top_five = set().union(*(by_project[name] for name in leaders[:5]))
    return {
        "eligible_pairs": len(eligible),
        "eligible_advisories": len(all_ids),
        "flipped_pairs": len(flipped),
        "flipped_advisories": len(flipped_ids),
        "flipped_projects": len(by_project),
        "bulk_commits": {
            commit: len(ids)
            for commit, ids in sorted(by_commit.items())
            if len(ids) >= 10
        },
        "largest_commit_advisories": max(map(len, by_commit.values()), default=0),
        "top_project": {
            "name": top,
            "flipped_advisories": len(by_project[top]) if top else 0,
            "share_of_flipped_advisories": len(by_project[top]) / len(flipped_ids)
            if top
            else 0,
            "without_top_flipped": len(remaining_flips),
            "without_top_eligible": len(remaining_ids),
            "without_top_share": len(remaining_flips) / len(remaining_ids)
            if remaining_ids
            else 0,
        },
        "top_five_project_names": leaders[:5],
        "top_five_flipped_advisories": len(top_five),
    }


def build(root=ROOT):
    data = root / "data"
    pairs_file = data / "first_last_pairs.jsonl.gz"
    with gzip.open(pairs_file, "rt", encoding="utf-8") as source:
        rows = [json.loads(line) for line in source]
    counts = json.loads((data / "first_last_counts.json").read_text(encoding="utf-8"))
    estimate = json.loads((root / "results/a6.json").read_text(encoding="utf-8"))
    result = audit_rows(rows)
    if (
        result["eligible_pairs"] != counts["all"]["pairs"]
        or result["eligible_advisories"] != counts["all"]["advisories"]
        or result["flipped_pairs"] != counts["all"]["flipped_pairs"]
        or result["flipped_advisories"] != counts["flipped_advisories"]
        or result["flipped_projects"] != counts["flipped_packages"]
        or result["bulk_commits"] != counts["bulk_commits"]
        or result["flipped_advisories"]
        != estimate["all"]["advisories"]["metrics"]["any"]["count"]
    ):
        raise ValueError("adversarial recount differs from headline")
    if not result["bulk_commits"] and estimate["all"] != estimate["without_bulk"]:
        raise ValueError("bulk sensitivity differs without bulk commits")

    independent_run = subprocess.run(
        [sys.executable, "-m", "tools.independent_headline"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    independent = json.loads(independent_run.stdout)
    for name in (
        "flipped_advisories",
        "flipped_packages",
        "newer_flipped_advisories",
        "newer_pypi_advisories",
    ):
        if independent[name] != counts[name]:
            raise ValueError(f"independent headline differs: {name}")
    if independent["invalid_advisories"] != [
        item["id"] for item in counts["invalid_bounds"]
    ]:
        raise ValueError("independent invalid-bound list differs")

    with gzip.open(data / "release_dates.json.gz", "rt", encoding="utf-8") as source:
        releases = json.load(source)
    source_index = json.loads((data / "source_index.json").read_text(encoding="utf-8"))
    if len(releases) != source_index["pypi_at_pin"]["packages"] or any(
        re.sub(r"[-_.]+", "-", name).lower() != name for name in releases
    ):
        raise ValueError("release project identity differs from normalized source")
    result.update(
        {
            "independent": independent,
            "whole_package_added_pairs": counts["whole_package_added_pairs"],
            "whole_package_removed_pairs": counts["whole_package_removed_pairs"],
            "normalized_release_projects": len(releases),
            "known_empty_release_keys": counts["known_empty_release_keys"],
            "missing_projects": counts["missing_projects"],
            "fully_deleted_release_count": None,
            "input_sha256": {
                "first_last_pairs.jsonl.gz": hashlib.sha256(
                    pairs_file.read_bytes()
                ).hexdigest(),
                "first_last_counts.json": hashlib.sha256(
                    (data / "first_last_counts.json").read_bytes()
                ).hexdigest(),
            },
        }
    )
    output = root / "results/a11.json"
    output.write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "flipped_advisories": result["flipped_advisories"],
                "top_project": result["top_project"],
                "largest_commit_advisories": result["largest_commit_advisories"],
                "known_empty_release_keys": result["known_empty_release_keys"],
            },
            sort_keys=True,
        )
    )
    return result


if __name__ == "__main__":
    build()
