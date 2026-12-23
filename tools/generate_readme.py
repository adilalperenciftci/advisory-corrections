import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def percent(value):
    return f"{100 * value:.2f}%"


def interval(metric):
    low, high = metric["ci95"]
    return f"{percent(low)}-{percent(high)}"


def example_row(item):
    releases = item["safe_to_affected"]
    shown = ", ".join(releases) if len(releases) < 4 else f"{len(releases)} releases"
    link = f"[{item['cve']}](https://github.com/advisories/{item['id']})"
    return (
        f"| {item['package']} | {link} | {item['first_range']} | {item['range_now']} "
        f"| {item['days']:,} days | {shown} |"
    )


def build(root=ROOT):
    source = read(root / "data/source_index.json")
    estimate = read(root / "results/a6.json")
    pypa = read(root / "results/a7.json")
    calibration = read(root / "results/a8_calibration.json")
    cases = read(root / "results/a8_cases.json")
    reviewed = read(root / "results/a8_reviewed.json")
    audit = read(root / "results/a8_evidence_audit.json")
    decision = read(root / "results/a9.json")
    adversarial = read(root / "results/a11.json")
    details = read(root / "results/details.json")
    literature = read(root / "data/literature.json")
    study = read(root / "data/named_fix_study.json")
    if not calibration["usable_at_90_percent"]:
        raise ValueError("code check calibration did not pass")
    if cases["answered_pairs"] != audit["counts"]["answered"]:
        raise ValueError("case evidence audit mismatch")
    if adversarial["flipped_advisories"] != decision["flipped_advisories"]:
        raise ValueError("adversarial recount mismatch")
    advisories = estimate["all"]["advisories"]
    curve = estimate["curve"]
    metrics = advisories["metrics"]
    missed = details["waits"]["missed"]
    if missed["advisories"] != metrics["missed"]["count"]:
        raise ValueError("waiting time count mismatch")
    named = details["named_fix"]
    earlier = details["earlier_study"]
    if named["advisories"] != missed["advisories"]:
        raise ValueError("named fix count mismatch")
    if earlier["found_here"] != earlier["pypi_cases"]:
        raise ValueError("a case of the earlier study is missing")
    sample = reviewed["sample"]
    all_answers = reviewed["reviewed"]
    top = adversarial["top_project"]
    pypa_counts = pypa["counts"]
    pypa_matched = pypa["flipped_pairs"] - pypa_counts["missing"]
    examples = "\n".join(example_row(item) for item in details["examples"])
    related = "\n".join(
        f"- [{item['title']}]({item['url']}). {item['measured']} {item['comparison']}"
        for item in literature
    )
    text = f"""# advisory-corrections

When a security advisory comes out, a scanner compares its version range with the release you run. That range can be edited later. This repository measures how often an edit changes the answer for a release that already existed on the first day, in which direction, and whether the published code agrees with the change.

It covers the reviewed PyPI advisories in the GitHub Advisory Database, from the start of its public history in February 2022 to 22 December 2026.

## Result

Of the {advisories["denominator"]:,} advisories for packages that already had a release on the first day:

| | advisories | share | 95% interval |
|---|---:|---:|---:|
| answer changed for at least one release | {metrics["any"]["count"]} | {percent(metrics["any"]["share"])} | {interval(metrics["any"])} |
| a release went from "safe" to "affected" | {metrics["missed"]["count"]} | {percent(metrics["missed"]["share"])} | {interval(metrics["missed"])} |
| a release went from "affected" to "safe" | {metrics["false_alarm"]["count"]} | {percent(metrics["false_alarm"]["share"])} | {interval(metrics["false_alarm"])} |

{metrics["both"]["count"]} advisories did both. If you had checked your release once, on the first day, {missed["advisories"]} advisories could have told you it was safe while they list it as affected now. Half of those took {missed["median_days"]} days or longer to change, and {missed["over_365_days"]} took more than a year.

In {named["named_fix_changed"]} of the {named["advisories"]}, a release first named as the fix is itself listed as affected now. The other {named["other_release"]} are about releases the first record didn't name as the fix, and {named["no_fix_named"]} of those had no fix named at all.

![Share of advisories whose answer changed, by days since the first range](results/advisory-time-curve.png)

The curve uses the {curve["n"]:,} advisories whose real first day is known, from March 2022 on. It corrects for the ones that are too new to have changed yet, so it ends above the shares in the table.

### Five to look up

| package | advisory | first range | range now | changed after | safe before, affected now |
|---|---|---|---|---:|---|
{examples}

The first range for grpcio named 1.53.0 as the fixed release. It is one of the two affected ones.

## Does the code agree?

An edit is no proof of a mistake, so [check.py](check.py) looks at the code. It takes the fix commit linked in the advisory, downloads the release from PyPI and searches its files for the lines the fix added or removed. It only reads files. Nothing is installed or run.

| | answers | agree with the range now | agree with the first range |
|---|---:|---:|---:|
| sample set by the protocol, one per package | {sample["size"]} | {sample["classes"]["real_correction"]} | {sample["classes"]["wrong_change"]} |
| every changed pair it could answer | {all_answers["answered_pairs"]} | {all_answers["classes"]["real_correction"]} | {all_answers["classes"]["wrong_change"]} |

On {calibration["advisories"]} advisories that never changed, {calibration["correct"]} of its {calibration["answers"]} answers matched the advisory. For {decision["no_answer_pairs"]} of the {decision["selected_pairs"]} changed pairs with a linked fix commit it had no answer.

One of those {sample["classes"]["wrong_change"]} is a miss of the method. Pillow 9.0.0 contains the commit linked for CVE-2022-22817, but the [9.0.1 release notes](https://pillow.readthedocs.io/en/stable/releasenotes/9.0.1.html) say that fix left lambda expressions open, so the range now is right. The count stays as it is because the rule was set before the run.

## Rebuild it

```bash
uv venv --python 3.13 && source .venv/bin/activate
uv pip install -r requirements.txt
python run.py
```

On Windows, activate with `.venv\\Scripts\\activate`. No network is needed and it takes about two minutes. Every result is rebuilt from the frozen inputs in [data/](data/), and the command fails if one differs from the committed file. CI does the same on every push.

## How it was done

[PROTOCOL.md](PROTOCOL.md) was committed before any result, followed by two clarifications on [package names](PROTOCOL-AMENDMENT-2026-12-23.md) and [the headline count](PROTOCOL-AMENDMENT-2026-12-23-HEADLINE.md). PyPI is the exploratory part. I had looked at it twice before, and the protocol says what I saw. npm and Maven are untouched and will be the real test.

The protocol asked for at least {decision["rule"]["go_flipped_min"]} changed advisories and at least {decision["rule"]["go_real_min"]} of {decision["rule"]["required_sample"]} code answers for the newer range before going on. The result is {decision["verdict"]}, so npm and Maven are next.

A second reader that shares no code with the first recounts the headline from the raw records and gets the same {adversarial["flipped_advisories"]}. [ADVERSARIAL.md](ADVERSARIAL.md) lists the ways the number could be wrong and what was tried. Without {top["name"]}, the project with the most changes ({top["flipped_advisories"]}), the share is {percent(top["without_top_share"])}. No single edit touched more than {adversarial["largest_commit_advisories"]} advisories.

PyPA keeps its own advisory database. It has a record for {pypa_matched} of the {pypa["flipped_pairs"]} changed pairs: {pypa_counts["later"]} give the newer answer and {pypa_counts["first"]} the first one. The two databases share sources, so this doesn't confirm either side.

Sources: github/advisory-database at `{source["pins"]["github"]}`, pypa/advisory-database at `{source["pins"]["pypa"]}`.

## Limits

- Changes are a lower bound on mistakes. An advisory that nobody rechecked can still be wrong.
- Popular packages may be checked more often than others.
- Everything comes from a single GitHub-reviewed database with one curation process.
- The code check covers only fix-side changes with a linked fix commit. A fix can also use different source lines, and a release that has the lines of a fix can still be vulnerable.
- Releases deleted from PyPI are invisible. {adversarial["missing_projects"]} projects are gone and {adversarial["known_empty_release_keys"]:,} releases have no files left.
- Advisories from before March 2022 start on the day the public history begins, so their real wait was longer.

## Related work

The closest is [Classification reversals in vulnerability advisories]({study["article"]}) by Cemil Emre Yavas, Nancy R. Mead and Lei Chen (Computers & Security, [code and data]({study["source"]})). It follows the release each advisory first names as the fix, in npm and PyPI, and finds {study["later_affected"]} of {study["followed_releases"]:,} later listed as affected. I found it after the protocol here was fixed. All {earlier["pypi_cases"]} of its PyPI cases are among the changes in this repository. What this one adds is every other release that was out on the first day, the opposite direction, and the check against the published code.

[depquiet](https://github.com/samuelrojas-dev/depquiet) by Samuel Rojas compares today's ranges with the fix commits, finds releases that are left out by mistake and sends corrections to GitHub. It asks which ranges are wrong now, not how they changed.

Also related:

{related}
- [Same Advisory, Different Answer: Encoding Equivalence Failures in OSV Vulnerability Consumers](https://arxiv.org/abs/2612.36260). How three tools read the same PyPI advisories differently when only the layout changes. It uses one frozen export.
- [Towards the Detection of Inconsistencies in Public Security Vulnerability Reports](https://www.usenix.org/conference/usenixsecurity19/presentation/dong) and [The (Un)Reliability of NVD Vulnerable Versions Data](https://arxiv.org/abs/1302.4133). Both check affected versions in the NVD against other sources at one point in time.

If you know other work on this, please open an issue.

## License

The code is Apache-2.0. The advisory records in `data/` come from the GitHub Advisory Database and the PyPA Advisory Database, both CC BY 4.0. [data/README.md](data/README.md) says what was kept and changed.
"""
    (root / "README.md").write_text(text, encoding="utf-8", newline="\n")
    print(f"README.md {len(text.splitlines())} lines")


if __name__ == "__main__":
    build()
