import hashlib
import json
from pathlib import Path

from calibration import summarize_calibration

ROOT = Path(__file__).resolve().parents[1]


def build(root=ROOT):
    source = root / "data/a8_calibration_raw.jsonl"
    rows = [
        json.loads(line) for line in source.read_text(encoding="utf-8").splitlines()
    ]
    result = summarize_calibration(rows)
    result["raw_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    result["check_sha256"] = hashlib.sha256(
        (root / "check.py").read_bytes()
    ).hexdigest()
    output = root / "results/a8_calibration.json"
    output.write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "advisories": result["advisories"],
                "packages": result["packages"],
                "eligible_advisories": result["eligible_advisories"],
                "answers": result["answers"],
                "correct": result["correct"],
                "no_answer_share": result["no_answer_share"],
                "by_answer": result["by_answer"],
                "usable_at_90_percent": result["usable_at_90_percent"],
            },
            sort_keys=True,
        )
    )
    return result


if __name__ == "__main__":
    build()
