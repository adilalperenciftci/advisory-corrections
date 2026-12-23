import argparse
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from review import apply_review, summarize_review
from sampling import select_sample

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sample_cases(cases, rejections, seed):
    rejected = {(item["id"], item["package"]) for item in rejections}
    sample = select_sample(cases, seed, 30, rejected)
    if len(sample) != 30:
        raise ValueError(f"only {len(sample)} answered packages in decision sample")
    return sample


def freeze(root, out):
    raw_file = root / "results/a8_cases.json"
    raw = read(raw_file)
    config = read(root / "data/analysis_config.json")
    rejections = read(out / "a8-rejections.json")
    apply_review(raw["cases"], rejections)
    sample = sample_cases(raw["cases"], rejections, config["sample_seed"])
    blind_file = out / "a8-blind-evidence.json"
    blind = read(blind_file)
    if len(blind) != 30:
        raise ValueError("blind evidence count mismatch")
    for observed, expected in zip(blind, sample):
        key = expected["id"] + "|" + expected["package"]
        if observed["key"] != key or observed.get("evidence_schema") != 2:
            raise ValueError(f"blind evidence selection mismatch: {key}")
        if {"answer", "class", "first", "later"} & observed.keys():
            raise ValueError(f"blind evidence exposed the classification: {key}")
        if observed["instrument_target_state"] != observed["rechecked_target_state"]:
            raise ValueError(f"release state mismatch: {key}")
        if observed["commit_url"] not in {
            item["commit"] for item in expected["evidence"]
        }:
            raise ValueError(f"unlinked deciding commit: {key}")
        version = expected["pick"]["flipped"]
        entry = expected["releases"][version][0]
        if (
            observed["release_url"] != entry["url"]
            or observed["archive_sha256"] != entry["digests"]["sha256"]
            or not observed["diff_sha256"]
            or not observed["files"]
        ):
            raise ValueError(f"incomplete release evidence: {key}")
        if not all(
            {
                "fix_changed_lines",
                "instrument_lines",
                "release_context",
                "release_file_sha256",
            }
            <= file.keys()
            for file in observed["files"]
        ):
            raise ValueError(f"incomplete line evidence: {key}")
        rule = observed["decision_rule"]
        if (
            rule["control_expected"] != expected["pick"]["expect"]
            or rule["flipped_observed"][0] != observed["instrument_target_state"]
            or rule["control_observed"][0] not in rule["control_allowed_states"]
        ):
            raise ValueError(f"invalid deciding rule: {key}")
    progress = {}
    for line in (
        (out / "a8-blind-progress.jsonl").read_text(encoding="utf-8").splitlines()
    ):
        item = json.loads(line)
        progress[item["key"]] = item
    rejected_evidence = []
    for item in rejections:
        key = item["id"] + "|" + item["package"]
        if key not in progress:
            raise ValueError(f"missing rejected case evidence: {key}")
        rejected_evidence.append(progress[key] | {"review_reason": item["reason"]})
    (out / "a8-rejected-cases.json").write_text(
        json.dumps(rejected_evidence, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    rejection_file = root / "data/a8_review_rejections.json"
    rejection_file.write_text(
        json.dumps(rejections, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    sample_keys = [item["key"] for item in blind]
    manual_seed = 20261224
    manual_order = sample_keys.copy()
    random.Random(manual_seed).shuffle(manual_order)
    if manual_order == sample_keys:
        raise ValueError("manual order did not change")
    manifest = {
        "raw_cases_sha256": digest(raw_file),
        "rejections_sha256": digest(rejection_file),
        "blind_evidence_sha256": digest(blind_file),
        "rejected_evidence_sha256": digest(out / "a8-rejected-cases.json"),
        "sample_seed": config["sample_seed"],
        "manual_seed": manual_seed,
        "manual_order": manual_order,
        "sample_cases": [
            {
                "key": item["key"],
                "commit_url": item["commit_url"],
                "diff_sha256": item["diff_sha256"],
                "release_url": item["release_url"],
                "archive_sha256": item["archive_sha256"],
                "evidence_sha256": hashlib.sha256(
                    json.dumps(item, sort_keys=True, separators=(",", ":")).encode()
                ).hexdigest(),
            }
            for item in blind
        ],
    }
    (root / "data/a8_review_manifest.json").write_text(
        json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    return build(root)


def build(root):
    raw_file = root / "results/a8_cases.json"
    raw = read(raw_file)
    rejections_file = root / "data/a8_review_rejections.json"
    rejections = read(rejections_file)
    manifest = read(root / "data/a8_review_manifest.json")
    config = read(root / "data/analysis_config.json")
    calibration = read(root / "results/a8_calibration.json")
    if not calibration["usable_at_90_percent"]:
        raise ValueError("code instrument failed calibration")
    if (
        digest(raw_file) != manifest["raw_cases_sha256"]
        or digest(rejections_file) != manifest["rejections_sha256"]
        or config["sample_seed"] != manifest["sample_seed"]
    ):
        raise ValueError("review input changed")
    reviewed = apply_review(raw["cases"], rejections)
    by_key = {(item["id"], item["package"]): item for item in reviewed}
    sample = sample_cases(raw["cases"], rejections, config["sample_seed"])
    keys = [item["id"] + "|" + item["package"] for item in sample]
    if keys != [item["key"] for item in manifest["sample_cases"]]:
        raise ValueError("review sample changed")
    selected = [by_key[item["id"], item["package"]] for item in sample]
    result = {
        "raw_cases_sha256": manifest["raw_cases_sha256"],
        "review_manifest_sha256": digest(root / "data/a8_review_manifest.json"),
        "blind_evidence_sha256": manifest["blind_evidence_sha256"],
        "manual_seed": manifest["manual_seed"],
        "check_sha256": raw["check_sha256"],
        "calibration_sha256": raw["calibration_sha256"],
        "raw": summarize_review(raw["cases"]),
        "reviewed": summarize_review(reviewed),
        "rejections": rejections,
        "sample": {
            "seed": config["sample_seed"],
            "size": len(selected),
            "classes": dict(
                sorted(Counter(item["class"] for item in selected).items())
            ),
            "by_direction": summarize_review(selected)["by_direction"],
            "cases": [
                {
                    "id": item["id"],
                    "package": item["package"],
                    "class": item["class"],
                    "direction": item["direction"],
                    "answer": item["answer"],
                    "flipped_version": item["pick"]["flipped"],
                    "evidence_sha256": manifest["sample_cases"][position][
                        "evidence_sha256"
                    ],
                }
                for position, item in enumerate(selected)
            ],
        },
    }
    (root / "results/a8_reviewed.json").write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "raw_answers": result["raw"]["answered_pairs"],
                "reviewed_answers": result["reviewed"]["answered_pairs"],
                "reviewed_classes": result["reviewed"]["classes"],
                "sample_classes": result["sample"]["classes"],
            },
            sort_keys=True,
        )
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("freeze", "offline"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.mode == "freeze":
        if args.out is None:
            parser.error("--out is required for freeze")
        freeze(args.root, args.out)
    else:
        build(args.root)
