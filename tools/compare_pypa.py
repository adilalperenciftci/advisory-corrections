import gzip
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml

from pypa_compare import classify_record, find_matches
from study import canonical_name
from tools.build_first_last import load_inputs

ROOT = Path(__file__).resolve().parents[1]


def build(root=ROOT, output=None):
    if output is None:
        output = root / "results/a7.json"
    source_index = json.loads(
        (root / "data/source_index.json").read_text(encoding="utf-8")
    )
    pypa_index = json.loads((root / "data/pypa_index.json").read_text(encoding="utf-8"))
    if source_index["pins"]["pypa"] != pypa_index["source_pin"]:
        raise ValueError("PyPA source pin mismatch")
    pairs_file = root / "data/first_last_pairs.jsonl.gz"
    if (
        hashlib.sha256(pairs_file.read_bytes()).hexdigest()
        != pypa_index["selection_sha256"]
    ):
        raise ValueError("PyPA selection no longer matches flipped pairs")
    archive = root / "data/pypa_records.jsonl.gz"
    if (
        hashlib.sha256(archive.read_bytes()).hexdigest()
        != pypa_index["pypa_records_sha256"]
    ):
        raise ValueError("PyPA frozen file hash mismatch")
    with gzip.open(pairs_file, "rt", encoding="utf-8") as source:
        flipped = [
            row
            for line in source
            if (row := json.loads(line))["status"] == "eligible"
            and row["outcome"] != "none"
        ]
    _, histories, _ = load_inputs(root)
    final = {
        advisory_id: next(
            revision["advisory"]
            for revision in reversed(history)
            if revision["advisory"] is not None
        )
        for advisory_id, history in histories.items()
    }
    records = defaultdict(list)
    parse_errors = []
    with gzip.open(archive, "rt", encoding="utf-8") as source:
        for line in source:
            frozen = json.loads(line)
            try:
                advisory = yaml.safe_load(frozen["yaml"])
            except yaml.YAMLError as error:
                parse_errors.append({"path": frozen["path"], "error": str(error)})
                continue
            if not isinstance(advisory, dict) or not advisory.get("id"):
                parse_errors.append(
                    {"path": frozen["path"], "error": "missing advisory mapping or ID"}
                )
                continue
            record = {
                "path": frozen["path"],
                "sha": frozen["sha"],
                "advisory": advisory,
            }
            for part in advisory.get("affected") or []:
                if part.get("package", {}).get("ecosystem") == "PyPI":
                    name = canonical_name(part["package"]["name"])
                    records[name].append(record)
    cases = []
    for row in flipped:
        matches = find_matches(
            final[row["id"]], row["package"], records[row["package"]]
        )
        item = {
            "id": row["id"],
            "package": row["package"],
            "outcome": row["outcome"],
            "flipped_releases": len(row["flipped"]),
            "match_count": len(matches),
        }
        if not matches:
            item["class"] = "missing"
        elif len(matches) > 1:
            item["class"] = "ambiguous"
            item["matches"] = [
                {
                    "id": match["advisory"]["id"],
                    "path": match["path"],
                    "sha": match["sha"],
                }
                for match in matches
            ]
        else:
            match = matches[0]
            item["match"] = {
                "id": match["advisory"]["id"],
                "path": match["path"],
                "sha": match["sha"],
                "basis": (
                    "direct_ghsa"
                    if row["id"].upper()
                    in {
                        str(value).upper()
                        for value in [
                            match["advisory"]["id"],
                            *(match["advisory"].get("aliases") or []),
                        ]
                    }
                    else "shared_alias"
                ),
            }
            item.update(classify_record(row["flipped"], row["package"], match))
        cases.append(item)
    cases.sort(key=lambda item: (item["id"], item["package"]))
    result = {
        "github_pin": source_index["pins"]["github"],
        "pypa_pin": pypa_index["source_pin"],
        "source_sha256": pypa_index["pypa_records_sha256"],
        "flipped_pairs": len(flipped),
        "selected_pypa_records": pypa_index["selected_records"],
        "parse_errors": parse_errors,
        "counts": dict(sorted(Counter(item["class"] for item in cases).items())),
        "cases": cases,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "flipped_pairs": result["flipped_pairs"],
                "counts": result["counts"],
                "parse_errors": len(parse_errors),
            },
            sort_keys=True,
        )
    )
    return result


if __name__ == "__main__":
    build()
