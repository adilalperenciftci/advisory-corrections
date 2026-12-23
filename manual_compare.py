import json
from collections import Counter
from pathlib import Path

CHOICES = {
    "fix_in_release": "safe",
    "old_code_in_release": "affected",
    "touched_code_absent": None,
    "cannot_tell": None,
}


def cell(value):
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def compare(root: Path, answers_file: Path, out: Path):
    manifest = json.loads(
        (root / "data/a8_review_manifest.json").read_text(encoding="utf-8")
    )
    submitted = json.loads(answers_file.read_text(encoding="utf-8"))
    if (
        submitted.get("schema_version") != 1
        or submitted.get("sample_sha256") != manifest["blind_evidence_sha256"]
        or submitted.get("manual_seed") != manifest["manual_seed"]
    ):
        raise ValueError("manual answers do not match the frozen sample")
    answers = submitted.get("answers")
    if not isinstance(answers, list) or len(answers) != len(manifest["manual_order"]):
        raise ValueError("manual answer count mismatch")
    keys = [item.get("id", "") + "|" + item.get("package", "") for item in answers]
    if keys != manifest["manual_order"]:
        raise ValueError("manual answer order mismatch")
    result = json.loads((root / "results/a8_reviewed.json").read_text(encoding="utf-8"))
    cases = {
        item["id"] + "|" + item["package"]: item for item in result["sample"]["cases"]
    }
    counts = Counter()
    rows = []
    for key, answer in zip(keys, answers):
        choice = answer.get("choice")
        note = answer.get("note", "")
        if choice is not None and choice not in CHOICES:
            raise ValueError(f"invalid manual choice: {key}")
        if not isinstance(note, str):
            raise TypeError(f"invalid manual note: {key}")
        code_answer = cases[key]["answer"]
        if choice is None:
            agreement = "unanswered"
        elif CHOICES[choice] is None:
            agreement = "unresolved"
        elif CHOICES[choice] == code_answer:
            agreement = "agree"
        else:
            agreement = "disagree"
        counts[agreement] += 1
        rows.append((key, choice or "", code_answer or "", agreement, note))
    lines = [
        "# Manual comparison",
        "",
        f"Sample SHA-256: `{manifest['blind_evidence_sha256']}`",
        "",
        f"Agreement: {counts['agree']}",
        f"Disagreement: {counts['disagree']}",
        f"Unresolved: {counts['unresolved']}",
        f"Unanswered: {counts['unanswered']}",
        "",
        "| Case | Manual answer | Code check | Comparison | Note |",
        "| --- | --- | --- | --- | --- |",
    ]
    lines.extend("| " + " | ".join(cell(value) for value in row) + " |" for row in rows)
    out.mkdir(parents=True, exist_ok=True)
    output = out / "manual-comparison.md"
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output
