import json
import re
import subprocess
import sys
from pathlib import Path

from tools.compare_snapshots import compare

ROOT = Path(__file__).resolve().parents[1]


def verify() -> dict:
    run = subprocess.run(
        [sys.executable, "ref.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    first = re.search(r"eligible (\d+) changed (\d+)", run.stdout)
    second = re.search(r"PyPI (\d+) changed (\d+)", run.stdout)
    if first is None or second is None:
        raise ValueError(f"unexpected reference output: {run.stdout}")
    reference = {
        "eligible": int(first[1]),
        "changed": int(first[2]),
        "pypi": int(second[1]),
        "pypi_changed": int(second[2]),
    }
    independent = compare(ROOT / "g0", ROOT / "g1")
    result = {"reference": reference, "independent": independent}
    if reference != independent:
        raise ValueError(result)
    path = ROOT / "data/reference_counts.json"
    path.write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True))
