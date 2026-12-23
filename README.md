# Advisory corrections

This is an exploratory measurement of revisions to published PyPI advisories. The protocol was committed before the analysis. The earlier PyPI looks and their counts are disclosed in [PROTOCOL.md](PROTOCOL.md). npm and Maven are reserved for later confirmation.

## Data and verdicts

GitHub advisory-database is pinned at `2aa26424b391f0b77b978c3f34e23236e675d928`. PyPA advisory-database is pinned at `34d86a00a1325e2fd8686c5223100b085027bc21`. The main result tests stable PEP 440 releases uploaded by t0, the first main-branch github-reviewed state with a range for the package. That time may differ from publication time. It applies OSV version and range rules to the first and last relevant advisory states. A delete followed by a re-add is not a correction. Withdrawn advisories and invalid version bounds are tracked separately.

257 of 6692 eligible advisory IDs changed an answer for an existing release (3.84%; 95% package-bootstrap interval 2.96% to 4.91%). The time curve is exploratory and treats withdrawal as a competing event. The [frozen inputs](data/) and [results](results/) are included in the repository.

## Published-code check

The fixed [check.py](check.py) instrument reads linked fix commits and PyPI release archives as data. It selects a changed release next to a later fix boundary and a control release on which the first and later advisory answers agree. It compares long added and removed source lines from the fix with release files. A target answer counts only when the control's code agrees with both advisory versions and the matching commits yield one answer. The check never installs, imports or runs a package under study. Archive entries with absolute paths, parent traversal or links are refused.

Calibration listed 205 unchanged advisories in 159 packages. Of these, 181 had adjacent releases, giving 362 answer opportunities. It answered 267, including 257 correct answers. For an "affected" answer, 129/130 were right (95% Wilson interval 95.77% to 99.86%). For a "safe" answer, 128/137 were right (95% Wilson interval 87.99% to 96.51%). The unanswered share was 26.24%. Both answer types passed the pre-set accuracy rule.

Among 121 changed advisory-package pairs with a fix-side boundary, control and linked commit, the instrument answered 59. Its stored commit states independently reproduce those answers. 16 pairs had no usable evidence and 46 had inconclusive evidence. A repeated generic line match was set to no answer, leaving 58 answered pairs. In the seeded decision sample, 27 of 30 code answers support the later advisory answer; 3 support the first.

Code-line agreement is limited evidence. A fix can be present in different source lines, and a release containing fix lines can still be vulnerable. The code check covers only fix-side changes with a linked fix commit. All package archives were read as files, with no package code executed.

## Exploratory decision

The fixed PyPI rule yields GO: 257 advisories flipped, and 27/30 selected code answers support the later version. The check had no answer for 63/121 selected pairs (52.07%). npm and Maven remain untested.

## Stress checks and limits

The [adversarial checks](ADVERSARIAL.md) compare an independent frozen-source recount with the headline. The largest project, ansible, has 25 of 257 flipped advisory IDs. Omitting it leaves 232/6626 (3.50%). The largest verdict-changing commit touched 7 advisory IDs, below the preset bulk threshold. The frozen PyPI response has 1007 empty version keys and 14 unavailable project endpoints; the number of fully deleted releases is unknown.

Observed corrections supported by code evidence are a lower bound on errors that could be found through later review; advisories that were never rechecked may still be wrong. A changed verdict is not automatically a correct fix. Popular packages may be checked more often. The main estimate uses a single GitHub-reviewed database and one curation process. The PyPA comparison can share source records, so it is not independent confirmation. The code check covers only fix-side changes with a linked fix commit; it cannot settle every changed range.

## Closest work read

- [Characterizing and Modeling the GitHub Security Advisories Review Pipeline](https://arxiv.org/abs/2602.06009): The frequency and timing of GitHub advisory review, including fast and slow review paths, in a broad GHSA corpus. It models whether and when an advisory is reviewed, not first-to-later affected-version verdict changes.
- [A Ground-Truth-Based Evaluation of Vulnerability Detection Across Multiple Ecosystems](https://arxiv.org/abs/2604.21111): Vulnerability detector outputs against a curated OSV-derived package-version snapshot across several ecosystems. It treats evolving advisory data as a snapshot limitation, but does not measure first-to-later range corrections for releases already present at publication.
- [Not Affected, Says Who? An Empirical Study of the Transparency and Verifiability of Vulnerability Exploitability eXchange (VEX) Claims](https://arxiv.org/abs/2612.06042): The explanation, cross-supplier consistency, checkability, update timestamps and withdrawal of VEX claims in three Linux supplier feeds. Its time analysis studies regeneration dates and deletions; the paper explicitly says it did not analyze CSAF revision histories. It does not estimate GHSA range-verdict corrections.

Among these works, we did not find a prior measurement of first-to-later GHSA affected-version verdict changes for PyPI releases already present when the advisory appeared. This is a bounded comparison with these papers, not a priority claim.
