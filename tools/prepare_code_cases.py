import gzip
import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

from check import COMMIT, pick, stable
from study import advisory_verdict
from tools.build_first_last import load_inputs

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT.parent / "pypi-json-cache"


def chosen_file(entries):
    item = min(
        entries,
        key=lambda file: (
            file["packagetype"] != "sdist",
            file["size"],
            file["filename"],
        ),
    )
    if urlparse(item["url"]).hostname != "files.pythonhosted.org":
        raise ValueError(f"unexpected release host: {item['url']}")
    return {key: item[key] for key in ("filename", "packagetype", "size", "url")} | {
        "digests": {"sha256": item["digests"]["sha256"]}
    }


def build(root=ROOT, cache=CACHE):
    manifest = json.loads(
        (root / "data/release_dates_manifest.json").read_text(encoding="utf-8")
    )
    _, histories, releases = load_inputs(root)
    with gzip.open(
        root / "data/first_last_pairs.jsonl.gz", "rt", encoding="utf-8"
    ) as source:
        rows = [
            row
            for line in source
            if (row := json.loads(line))["status"] == "eligible"
            and row["outcome"] != "none"
        ]
    source_hashes = {}
    project_cache = {}
    cases = []
    for row in rows:
        name = row["package"]
        if name not in project_cache:
            path = cache / f"{name}.json"
            payload = path.read_bytes()
            digest = hashlib.sha256(payload).hexdigest()
            if digest != manifest["projects"][name]["raw_sha256"]:
                raise ValueError(f"PyPI JSON hash mismatch: {name}")
            project_cache[name] = json.loads(payload)
            source_hashes[name] = digest
        project = project_cache[name]
        history = histories[row["id"]]
        first = next(
            revision["advisory"]
            for revision in history
            if revision["commit"] == row["first_commit"]
            and revision["advisory"] is not None
        )
        final = next(
            revision["advisory"]
            for revision in reversed(history)
            if revision["advisory"] is not None
        )
        dates = {item["version"]: item["first_upload"] for item in releases[name]}
        cutoff = datetime.fromtimestamp(row["t0"], tz=UTC)
        versions = stable(project["releases"])
        vs = [
            [
                version,
                datetime.fromisoformat(dates[version]) <= cutoff,
                advisory_verdict(first, name, parsed),
                advisory_verdict(final, name, parsed),
            ]
            for parsed, version in versions
        ]
        selected = pick(
            [
                (parsed, name, existed, before, after)
                for (parsed, _), (name, existed, before, after) in zip(versions, vs)
            ]
        )
        refs = sorted(
            {
                match
                for reference in final.get("references") or []
                for match in COMMIT.findall(reference["url"])
            }
        )
        item = {
            "id": row["id"],
            "package": name,
            "outcome": row["outcome"],
            "t0": row["t0"],
            "vs": vs,
            "refs": refs,
            "advisory_url": f"https://github.com/advisories/{row['id']}",
            "title": final.get("summary") or row["id"],
        }
        if selected is None:
            item["status"] = "no_boundary_control"
        elif not refs:
            item["status"] = "no_linked_commit"
        else:
            flipped, control, expect = selected
            if not any(change["version"] == flipped for change in row["flipped"]):
                raise ValueError(f"selected release did not flip: {row['id']} {name}")
            item["status"] = "selected"
            item["pick"] = {
                "flipped": flipped,
                "control": control,
                "expect": expect,
            }
            item["releases"] = {
                version: [chosen_file(project["releases"][version])]
                for version in (flipped, control)
            }
        cases.append(item)
    cases.sort(key=lambda item: (item["id"], item["package"]))
    output = root / "data/a8_candidates.jsonl.gz"
    with (
        output.open("wb") as packed,
        gzip.GzipFile(filename="", fileobj=packed, mode="wb", mtime=0) as destination,
    ):
        for item in cases:
            destination.write(
                (
                    json.dumps(item, sort_keys=True, separators=(",", ":")) + "\n"
                ).encode()
            )
    index = {
        "check_sha256": hashlib.sha256((root / "check.py").read_bytes()).hexdigest(),
        "candidates_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "pypi_json_sha256": dict(sorted(source_hashes.items())),
        "counts": dict(sorted(Counter(item["status"] for item in cases).items())),
        "pairs": len(cases),
        "packages": len(source_hashes),
        "selected_packages": len(
            {item["package"] for item in cases if item["status"] == "selected"}
        ),
        "linked_pairs": sum(bool(item["refs"]) for item in cases),
        "unlinked_pairs": sum(not item["refs"] for item in cases),
        "pickable_pairs": sum(
            item["status"] != "no_boundary_control" for item in cases
        ),
    }
    (root / "data/a8_candidate_index.json").write_text(
        json.dumps(index, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "pairs": index["pairs"],
                "packages": index["packages"],
                "selected_packages": index["selected_packages"],
                "linked_pairs": index["linked_pairs"],
                "unlinked_pairs": index["unlinked_pairs"],
                "pickable_pairs": index["pickable_pairs"],
                "counts": index["counts"],
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    build()
