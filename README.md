# advisory-corrections

When a security advisory comes out, a scanner compares its version range with the release you run. That range can be edited later. This repository measures how often an edit changes the answer for a release that already existed on the first day, in which direction, and whether the published code agrees with the change.

It covers the reviewed PyPI advisories in the GitHub Advisory Database, from the start of its public history in February 2022 to 22 December 2026.

## Result

Of the 6,692 advisories for packages that already had a release on the first day:

| | advisories | share | 95% interval |
|---|---:|---:|---:|
| answer changed for at least one release | 257 | 3.84% | 2.96%-4.91% |
| a release went from "safe" to "affected" | 126 | 1.88% | 1.35%-2.47% |
| a release went from "affected" to "safe" | 142 | 2.12% | 1.53%-2.91% |

11 advisories did both. If you had checked your release once, on the first day, 126 advisories could have told you it was safe while they list it as affected now. Half of those took 149 days or longer to change, and 48 took more than a year.

In 38 of the 126, a release first named as the fix is itself listed as affected now. The other 88 are about releases the first record didn't name as the fix, and 64 of those had no fix named at all.

![Share of advisories whose answer changed, by days since the first range](results/advisory-time-curve.png)

The curve uses the 5,975 advisories whose real first day is known, from March 2022 on. It corrects for the ones that are too new to have changed yet, so it ends above the shares in the table.

### Five to look up

| package | advisory | first range | range now | changed after | safe before, affected now |
|---|---|---|---|---:|---|
| grpcio | [CVE-2023-32732](https://github.com/advisories/GHSA-9hxf-ppjv-w6rq) | < 1.53.0 | >= 1.53.0, < 1.53.1 or >= 1.54.0, < 1.54.2 | 768 days | 1.53.0, 1.54.0 |
| open-webui | [CVE-2024-7983](https://github.com/advisories/GHSA-5v9m-57mq-qc75) | <= 0.3.8 | < 0.5.13 | 632 days | 48 releases |
| numpy | [CVE-2019-6446](https://github.com/advisories/GHSA-9fq2-x9r6-wfmf) | <= 1.16.0 | < 1.16.3 | 1,083 days | 1.16.1, 1.16.2 |
| apache-airflow | [CVE-2021-45229](https://github.com/advisories/GHSA-65xw-pcqw-hjrh) | < 2.2.3 | < 2.2.4rc1 | 736 days | 2.2.3 |
| bottle | [CVE-2016-9964](https://github.com/advisories/GHSA-j6f7-hghw-g437) | < 0.12.10 | >= 0.10.1, < 0.12.11 | 835 days | 0.12.10 |

The first range for grpcio named 1.53.0 as the fixed release. It is one of the two affected ones.

## Does the code agree?

An edit is no proof of a mistake, so [check.py](check.py) looks at the code. It takes the fix commit linked in the advisory, downloads the release from PyPI and searches its files for the lines the fix added or removed. It only reads files. Nothing is installed or run.

| | answers | agree with the range now | agree with the first range |
|---|---:|---:|---:|
| sample set by the protocol, one per package | 30 | 27 | 3 |
| every changed pair it could answer | 58 | 53 | 5 |

On 205 advisories that never changed, 257 of its 267 answers matched the advisory. For 63 of the 121 changed pairs with a linked fix commit it had no answer.

One of those 3 is a miss of the method. Pillow 9.0.0 contains the commit linked for CVE-2022-22817, but the [9.0.1 release notes](https://pillow.readthedocs.io/en/stable/releasenotes/9.0.1.html) say that fix left lambda expressions open, so the range now is right. The count stays as it is because the rule was set before the run.

## Rebuild it

```bash
uv venv --python 3.13 && source .venv/bin/activate
uv pip install -r requirements.txt
python run.py
```

On Windows, activate with `.venv\Scripts\activate`. No network is needed and it takes about two minutes. Every result is rebuilt from the frozen inputs in [data/](data/), and the command fails if one differs from the committed file. CI does the same on every push.

## How it was done

[PROTOCOL.md](PROTOCOL.md) was committed before any result, followed by two clarifications on [package names](PROTOCOL-AMENDMENT-2026-12-23.md) and [the headline count](PROTOCOL-AMENDMENT-2026-12-23-HEADLINE.md). PyPI is the exploratory part. I had looked at it twice before, and the protocol says what I saw. npm and Maven are untouched and will be the real test.

The protocol asked for at least 100 changed advisories and at least 24 of 30 code answers for the newer range before going on. The result is GO, so npm and Maven are next.

A second reader that shares no code with the first recounts the headline from the raw records and gets the same 257. [ADVERSARIAL.md](ADVERSARIAL.md) lists the ways the number could be wrong and what was tried. Without ansible, the project with the most changes (25), the share is 3.50%. No single edit touched more than 7 advisories.

PyPA keeps its own advisory database. It has a record for 261 of the 267 changed pairs: 183 give the newer answer and 62 the first one. The two databases share sources, so this doesn't confirm either side.

Sources: github/advisory-database at `2aa26424b391f0b77b978c3f34e23236e675d928`, pypa/advisory-database at `34d86a00a1325e2fd8686c5223100b085027bc21`.

## Limits

- Changes are a lower bound on mistakes. An advisory that nobody rechecked can still be wrong.
- Popular packages may be checked more often than others.
- Everything comes from a single GitHub-reviewed database with one curation process.
- The code check covers only fix-side changes with a linked fix commit. A fix can also use different source lines, and a release that has the lines of a fix can still be vulnerable.
- Releases deleted from PyPI are invisible. 14 projects are gone and 1,007 releases have no files left.
- Advisories from before March 2022 start on the day the public history begins, so their real wait was longer.

## Related work

The closest is [Classification reversals in vulnerability advisories](https://doi.org/10.1016/j.cose.2026.105277) by Cemil Emre Yavas, Nancy R. Mead and Lei Chen (Computers & Security, [code and data](https://github.com/cemildocuments/advisory-reversals)). It follows the release each advisory first names as the fix, in npm and PyPI, and finds 30 of 4,130 later listed as affected. I found it after the protocol here was fixed. All 13 of its PyPI cases are among the changes in this repository. What this one adds is every other release that was out on the first day, the opposite direction, and the check against the published code.

[depquiet](https://github.com/samuelrojas-dev/depquiet) by Samuel Rojas compares today's ranges with the fix commits, finds releases that are left out by mistake and sends corrections to GitHub. It asks which ranges are wrong now, not how they changed.

Also related:

- [Characterizing and Modeling the GitHub Security Advisories Review Pipeline](https://arxiv.org/abs/2602.06009). How often and how fast GitHub reviews advisories. It doesn't look at edits to the affected versions after that.
- [A Ground-Truth-Based Evaluation of Vulnerability Detection Across Multiple Ecosystems](https://arxiv.org/abs/2604.21111). How well scanners match an OSV snapshot across ecosystems. An appendix compares it with a second snapshot 13 days later, but not the edits to the ranges.
- [Not Affected, Says Who? An Empirical Study of the Transparency and Verifiability of Vulnerability Exploitability eXchange (VEX) Claims](https://arxiv.org/abs/2612.06042). How three Linux vendors explain and withdraw "not affected" statements in VEX files. It doesn't analyze the revision histories.
- [Same Advisory, Different Answer: Encoding Equivalence Failures in OSV Vulnerability Consumers](https://arxiv.org/abs/2612.36260). How three tools read the same PyPI advisories differently when only the layout changes. It uses one frozen export.
- [Towards the Detection of Inconsistencies in Public Security Vulnerability Reports](https://www.usenix.org/conference/usenixsecurity19/presentation/dong) and [The (Un)Reliability of NVD Vulnerable Versions Data](https://arxiv.org/abs/1302.4133). Both check affected versions in the NVD against other sources at one point in time.

If you know other work on this, please open an issue.

## License

The code is Apache-2.0. The advisory records in `data/` come from the GitHub Advisory Database and the PyPA Advisory Database, both CC BY 4.0. [data/README.md](data/README.md) says what was kept and changed.
