import gzip
import json
from pathlib import Path

from packaging.version import Version

from details import DAY, fix_counts, named_fixes, range_text, waits
from frozen import write_json
from study import canonical_name, package_parts
from tools.build_first_last import load_inputs

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = (
    ("GHSA-9hxf-ppjv-w6rq", "grpcio"),
    ("GHSA-5v9m-57mq-qc75", "open-webui"),
    ("GHSA-9fq2-x9r6-wfmf", "numpy"),
    ("GHSA-65xw-pcqw-hjrh", "apache-airflow"),
    ("GHSA-j6f7-hghw-g437", "bottle"),
)


def first_state(history, package):
    return next(
        item["advisory"]
        for item in history
        if item["advisory"]
        and any(part.get("ranges") for part in package_parts(item["advisory"], package))
    )


def missed_releases(row):
    return [item["version"] for item in row["flipped"] if not item["first"]]


def example(row, history):
    package = row["package"]
    first = first_state(history, package)
    last = next(item["advisory"] for item in reversed(history) if item["advisory"])
    missed = missed_releases(row)
    changed = min(row["lasting"][version]["time"] for version in missed)
    return {
        "id": row["id"],
        "cve": next(name for name in last["aliases"] if name.startswith("CVE-")),
        "package": package,
        "first_range": range_text(package_parts(first, package)),
        "range_now": range_text(package_parts(last, package)),
        "days": int((changed - row["t0"]) / DAY),
        "safe_to_affected": missed,
    }


def named_fix(rows, histories):
    return fix_counts(
        [
            {
                "id": row["id"],
                "fixes": named_fixes(
                    package_parts(
                        first_state(histories[row["id"]], row["package"]),
                        row["package"],
                    )
                ),
                "releases": {Version(name) for name in missed_releases(row)},
            }
            for row in rows
            if row["status"] == "eligible" and missed_releases(row)
        ]
    )


def earlier_study(by_key, root):
    """Look up the PyPI cases of Yavas, Mead and Chen among the changes found here."""
    study = json.loads((root / "data/named_fix_study.json").read_text(encoding="utf-8"))
    cases = study["pypi_cases"]
    found = 0
    for case in cases:
        row = by_key[case["id"], canonical_name(case["package"])]
        found += Version(case["version"]) in map(Version, missed_releases(row))
    return {"pypi_cases": len(cases), "found_here": found}


def build(root=ROOT):
    with gzip.open(
        root / "data/first_last_pairs.jsonl.gz", "rt", encoding="utf-8"
    ) as source:
        rows = [json.loads(line) for line in source]
    by_key = {(row["id"], row["package"]): row for row in rows}
    _, histories, _ = load_inputs(root)
    result = {
        "waits": waits(rows),
        "named_fix": named_fix(rows, histories),
        "earlier_study": earlier_study(by_key, root),
        "examples": [example(by_key[key], histories[key[0]]) for key in EXAMPLES],
    }
    write_json(root / "results/details.json", result)
    return result


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
