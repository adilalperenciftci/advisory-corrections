import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def rows(path):
    with gzip.open(path, "rt", encoding="utf-8") as source:
        return [json.loads(line) for line in source]


def verify(root=ROOT):
    index = json.loads(
        (root / "data/a8_candidate_index.json").read_text(encoding="utf-8")
    )
    source = root / "data/a8_case_evidence.jsonl.gz"
    observed = {(item["id"], item["package"]): item for item in rows(source)}
    candidates = [
        item
        for item in rows(root / "data/a8_candidates.jsonl.gz")
        if item["status"] == "selected"
    ]
    if (
        len(observed) != len(candidates)
        or len(candidates) != index["counts"]["selected"]
    ):
        raise ValueError("case count mismatch")
    counts = Counter()
    empty_packages = Counter()
    for candidate in candidates:
        key = candidate["id"], candidate["package"]
        item = observed[key]
        if item["candidate_sha256"] != index["candidates_sha256"]:
            raise ValueError(f"candidate hash mismatch: {key}")
        flipped = candidate["pick"]["flipped"]
        control = candidate["pick"]["control"]
        allowed = (
            {"unfixed"}
            if candidate["pick"]["expect"] == "affected"
            else {"fixed", "absent"}
        )
        states = {
            event[flipped][0]
            for event in item["evidence"]
            if event[control][0] in allowed
            and event[flipped][0] in {"fixed", "unfixed"}
        }
        answer = (
            {"fixed": "safe", "unfixed": "affected"}[next(iter(states))]
            if len(states) == 1
            else None
        )
        if answer != item["answer"]:
            raise ValueError(f"fixed instrument answer mismatch: {key}")
        if answer is None:
            if item["evidence"]:
                counts["inconclusive_evidence"] += 1
            else:
                counts["empty_evidence"] += 1
                empty_packages[candidate["package"]] += 1
        else:
            counts["answered"] += 1
    result = {
        "selected": len(candidates),
        "counts": dict(sorted(counts.items())),
        "empty_evidence_packages": dict(sorted(empty_packages.items())),
        "evidence_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    }
    (root / "results/a8_evidence_audit.json").write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    verify()
