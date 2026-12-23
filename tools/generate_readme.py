import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def percent(value):
    return f"{100 * value:.2f}%"


def build(root=ROOT):
    source = read(root / "data/source_index.json")
    estimate = read(root / "results/a6.json")
    calibration = read(root / "results/a8_calibration.json")
    cases = read(root / "results/a8_cases.json")
    reviewed = read(root / "results/a8_reviewed.json")
    audit = read(root / "results/a8_evidence_audit.json")
    decision = read(root / "results/a9.json")
    if not calibration["usable_at_90_percent"]:
        raise ValueError("code check calibration did not pass")
    if cases["answered_pairs"] != audit["counts"]["answered"]:
        raise ValueError("case evidence audit mismatch")
    advisories = estimate["all"]["advisories"]
    rate = advisories["metrics"]["any"]
    affected = calibration["by_answer"]["affected"]
    safe = calibration["by_answer"]["safe"]
    text = f"""# Advisory corrections

This is an exploratory measurement of revisions to published PyPI advisories. The protocol was committed before the analysis. The earlier PyPI looks and their counts are disclosed in [PROTOCOL.md](PROTOCOL.md). npm and Maven are reserved for later confirmation.

## Data and verdicts

GitHub advisory-database is pinned at `{source["pins"]["github"]}`. PyPA advisory-database is pinned at `{source["pins"]["pypa"]}`. The main result tests stable PEP 440 releases uploaded by the advisory's first relevant publication time. It applies OSV version and range rules to the first and last relevant advisory states. A delete followed by a re-add is not a correction. Withdrawn advisories and invalid version bounds are tracked separately.

{rate["count"]} of {advisories["denominator"]} eligible advisory IDs changed an answer for an existing release ({percent(rate["share"])}; 95% package-bootstrap interval {percent(rate["ci95"][0])} to {percent(rate["ci95"][1])}). The time curve is exploratory and treats withdrawal as a competing event. The [frozen inputs](data/) and [results](results/) are included in the repository.

## Published-code check

The fixed [check.py](check.py) instrument reads linked fix commits and PyPI release archives as data. It selects a changed release next to a later fix boundary and a control release on which the first and later advisory answers agree. It compares long added and removed source lines from the fix with release files. A target answer counts only when the control's code agrees with both advisory versions and the matching commits yield one answer. The check never installs, imports or runs a package under study. Archive entries with absolute paths, parent traversal or links are refused.

Calibration listed {calibration["advisories"]} unchanged advisories in {calibration["packages"]} packages. Of these, {calibration["eligible_advisories"]} had adjacent releases, giving {calibration["answer_opportunities"]} answer opportunities. It answered {calibration["answers"]}, including {calibration["correct"]} correct answers. For an "affected" answer, {affected["correct"]}/{affected["answers"]} were right (95% Wilson interval {percent(affected["ci95"][0])} to {percent(affected["ci95"][1])}). For a "safe" answer, {safe["correct"]}/{safe["answers"]} were right (95% Wilson interval {percent(safe["ci95"][0])} to {percent(safe["ci95"][1])}). The unanswered share was {percent(calibration["no_answer_share"])}. Both answer types passed the pre-set accuracy rule.

Among {cases["selected_pairs"]} changed advisory-package pairs with a fix-side boundary, control and linked commit, the instrument answered {cases["answered_pairs"]}. Its stored commit states independently reproduce those answers. {audit["counts"]["empty_evidence"]} pairs had no usable evidence and {audit["counts"]["inconclusive_evidence"]} had inconclusive evidence. A repeated generic line match was set to no answer, leaving {reviewed["reviewed"]["answered_pairs"]} answered pairs. In the seeded decision sample, {reviewed["sample"]["classes"]["real_correction"]} of {reviewed["sample"]["size"]} code answers support the later advisory answer; {reviewed["sample"]["classes"]["wrong_change"]} support the first.

Code-line agreement is limited evidence. A fix can use different lines, and a release containing fix lines can still be vulnerable. The code check covers only fix-side changes with a linked fix commit. All package archives were read as files, with no package code executed.

## Exploratory decision

The fixed PyPI rule yields {decision["verdict"]}: {decision["flipped_advisories"]} advisories flipped, and {decision["sample_real_corrections"]}/{decision["sample_size"]} selected code answers support the later version. The check had no answer for {decision["no_answer_pairs"]}/{decision["selected_pairs"]} selected pairs ({percent(decision["no_answer_share"])}). npm and Maven remain untested.
"""
    (root / "README.md").write_text(text, encoding="utf-8")
    print(f"README.md {len(text.splitlines())} lines")


if __name__ == "__main__":
    build()
