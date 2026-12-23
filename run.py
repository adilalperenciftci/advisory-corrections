import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path

from manual_compare import compare


def rebuild(root: Path, out: Path) -> None:
    from tools.analyze_calibration import build as build_calibration
    from tools.audit_adversarial import build as build_adversarial
    from tools.build_first_last import build as build_pairs
    from tools.compare_pypa import build as build_pypa
    from tools.estimate import build as build_estimates
    from tools.finalize_review import build as build_review
    from tools.generate_readme import build as build_readme
    from tools.make_decision import build as build_decision
    from tools.run_code_cases import build_offline as build_cases
    from tools.verify_code_evidence import verify as verify_evidence

    data = root / "data"
    source = json.loads((data / "source_index.json").read_text(encoding="utf-8"))
    release = json.loads(
        (data / "release_dates_manifest.json").read_text(encoding="utf-8")
    )
    pypa = json.loads((data / "pypa_index.json").read_text(encoding="utf-8"))
    expected = {
        **source["frozen_sha256"],
        "release_dates.json.gz": release["sha256"],
        "pypa_records.jsonl.gz": pypa["pypa_records_sha256"],
    }
    for name, digest in expected.items():
        if hashlib.sha256((data / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"frozen input hash mismatch: {name}")

    results = root / "results"
    results.mkdir(exist_ok=True)
    build_pairs(root, data)
    figure = results / "advisory-time-curve.png"
    build_estimates(root, results / "a6.json", figure)
    build_pypa(root)
    build_calibration(root)
    build_cases(root)
    verify_evidence(root)
    build_review(root)
    build_decision(root)
    build_adversarial(root)
    build_readme(root)
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(figure, out / figure.name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manual", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    out = Path(os.environ.get("ADVISORY_OUT", root.parent / "out"))
    if args.manual is not None:
        print(compare(root, args.manual, out))
    else:
        rebuild(root, out)


if __name__ == "__main__":
    main()
