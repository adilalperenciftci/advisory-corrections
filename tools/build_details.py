import gzip
import json
from pathlib import Path

from details import DAY, range_text, waits
from study import package_parts
from tools.build_first_last import load_inputs

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = (
    ("GHSA-9hxf-ppjv-w6rq", "grpcio"),
    ("GHSA-5v9m-57mq-qc75", "open-webui"),
    ("GHSA-9fq2-x9r6-wfmf", "numpy"),
    ("GHSA-65xw-pcqw-hjrh", "apache-airflow"),
    ("GHSA-j6f7-hghw-g437", "bottle"),
)


def example(row, history):
    package = row["package"]
    states = [item["advisory"] for item in history if item["advisory"] is not None]
    first = next(
        state
        for state in states
        if any(part.get("ranges") for part in package_parts(state, package))
    )
    missed = [item["version"] for item in row["flipped"] if not item["first"]]
    changed = min(row["lasting"][version]["time"] for version in missed)
    return {
        "id": row["id"],
        "cve": next(name for name in states[-1]["aliases"] if name.startswith("CVE-")),
        "package": package,
        "first_range": range_text(package_parts(first, package)),
        "range_now": range_text(package_parts(states[-1], package)),
        "days": int((changed - row["t0"]) / DAY),
        "safe_to_affected": missed,
    }


def build(root=ROOT):
    with gzip.open(
        root / "data/first_last_pairs.jsonl.gz", "rt", encoding="utf-8"
    ) as source:
        rows = [json.loads(line) for line in source]
    by_key = {(row["id"], row["package"]): row for row in rows}
    _, histories, _ = load_inputs(root)
    result = {
        "waits": waits(rows),
        "examples": [example(by_key[key], histories[key[0]]) for key in EXAMPLES],
    }
    (root / "results/details.json").write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
