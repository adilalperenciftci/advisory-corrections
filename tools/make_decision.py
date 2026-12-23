import hashlib
import json
from pathlib import Path

from decision import RULE, decide

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def build(root=ROOT):
    estimate_file = root / "results/a6.json"
    review_file = root / "results/a8_reviewed.json"
    estimate = read(estimate_file)
    review = read(review_file)
    flipped = estimate["all"]["advisories"]["metrics"]["any"]["count"]
    selected = review["sample"]
    if (
        len(selected["cases"]) != selected["size"]
        or len({item["package"] for item in selected["cases"]}) != selected["size"]
        or any(item["answer"] is None for item in selected["cases"])
    ):
        raise ValueError("decision sample is not made of answered, distinct packages")
    real = selected["classes"].get("real_correction", 0)
    verdict = decide(flipped, real, selected["size"])
    all_pairs = review["reviewed"]
    no_answer = all_pairs["classes"].get("no_answer", 0)
    if no_answer + all_pairs["answered_pairs"] != all_pairs["selected_pairs"]:
        raise ValueError("no-answer total mismatch")
    by_direction = {}
    for direction, counts in all_pairs["by_direction"].items():
        total = sum(counts.values())
        by_direction[direction] = {
            "pairs": total,
            "no_answer": counts.get("no_answer", 0),
            "no_answer_share": counts.get("no_answer", 0) / total,
        }
    result = {
        "verdict": verdict,
        "scope": "exploratory PyPI only",
        "rule": RULE,
        "flipped_advisories": flipped,
        "sample_size": selected["size"],
        "sample_real_corrections": real,
        "sample_wrong_changes": selected["classes"].get("wrong_change", 0),
        "selected_pairs": all_pairs["selected_pairs"],
        "answered_pairs": all_pairs["answered_pairs"],
        "no_answer_pairs": no_answer,
        "no_answer_share": no_answer / all_pairs["selected_pairs"],
        "no_answer_by_direction": by_direction,
        "a6_sha256": hashlib.sha256(estimate_file.read_bytes()).hexdigest(),
        "a8_reviewed_sha256": hashlib.sha256(review_file.read_bytes()).hexdigest(),
        "check_sha256": review["check_sha256"],
    }
    (root / "results/a9.json").write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "verdict": verdict,
                "flipped_advisories": flipped,
                "sample_real_corrections": real,
                "sample_size": selected["size"],
                "no_answer_pairs": no_answer,
                "selected_pairs": all_pairs["selected_pairs"],
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    build()
