# Advisory answer changes: day-one protocol

## Question and scope

For a package release already available when an advisory first entered the reviewed database, compare its affected verdict at that first state with the verdict at the pinned final state. Count changes from safe to affected (missed), affected to safe (false alarm), both directions in different releases, and none. This is an exploratory PyPI measurement. npm and Maven are the confirmatory test for later; neither is examined in this run.

The source is the first-parent history of `advisories/github-reviewed` in `github/advisory-database`, ending at `2aa26424b391f0b77b978c3f34e23236e675d928`. The second database is `pypa/advisory-database` at `34d86a00a1325e2fd8686c5223100b085027bc21`. The earlier reference snapshot for the reader check is `308f9cac9cc06441474024e0bdf71c1cc6149811`. All database comparisons use these commits. Package release dates are frozen from the PyPI project JSON responses with their source hashes, retrieval times, first upload time and yanked flag. The final database commit time is the observation cutoff.

## Pre-protocol disclosure

Two quick looks at PyPI were taken before this protocol. The first compared 2023-12-31 with 2026-12-22 and saw 143 widened, 62 narrowed, 25 both, 89 unclear. The second compared the first and last state of each advisory and did not print direction: 258 advisories in 139 packages flipped for a version that existed at t0, 189 of them with t0 on or after 2022-03-01. The code check described below was tried on the flipped cases, and only the number of answers was printed, not the answers. PyPI is exploratory and the GO rule's count was known to be above 100 before this protocol was fixed. The 30-case verdict threshold and direction remain unobserved here. npm and Maven remain the confirmatory test for later.

## Eligibility and verdicts

An advisory-package pair enters at t0, the first main-branch commit where that advisory is present in github-reviewed with a range for the PyPI package. The time-curve cohort has t0 on or after 2022-03-01. Older pairs are tabulated separately because early history may be missing. A package name is compared case-insensitively. A package added or removed as a whole is a separate administrative change, not a version verdict flip. A deletion followed by re-addition is not itself a correction; in particular, the two large delete/re-add commits are not flip events.

The tested releases are stable PEP 440 versions first uploaded at or before t0. Pre-releases and dev releases are excluded; post releases are eligible. A release uploaded later is never added to the main denominator, even if it is a backport. Yanked status is recorded, not used to erase a release. Missing or deleted PyPI releases are not guessed. Count explicit version strings absent from the frozen release list, and state that the total number of deleted releases is unknown. A bound that cannot be parsed as PEP 440 excludes the whole advisory from verdict analysis and is listed by ID and bound.

A release is affected when it appears in `versions` or falls inside any OSV affected range. An `introduced` event is inclusive; `fixed` and `limit` are exclusive; `last_affected` is inclusive. Apply `database_specific.last_known_affected_version_range` as an upper bound when a range has no `fixed` or `last_affected` event. Compare PEP 440 versions after parsing, while preserving the original strings and events for the audit. Reject malformed ranges explicitly; an error is not a safe verdict.

The headline compares each eligible release's first verdict at t0 with its verdict at the pinned final state. A pair is missed if at least one release moves from safe to affected, false alarm if at least one moves from affected to safe, both if it has each direction, or none. The share denominator is eligible advisory-package pairs with at least one pre-t0 release and valid bounds. The withdrawn advisories, CWE-506 advisories, whole-package additions or removals, and changes reverted within 7 days to the first verdict are reported in separate counts. A transient reversal is not a final-state flip. A final-state flip is assigned to the first commit that introduced its lasting changed verdict.

Mark a commit as a bulk edit when it changes version verdicts in 10 or more advisories. Report every headline count and share once with all eligible pairs and once after excluding pairs whose lasting flip depends on a bulk edit. Keep the denominator explicit for both. Compare the first and final state as an independent checkpoint before estimating rates; investigate a material disagreement with the pre-protocol 258-advisory, 139-package observation.

## Estimates and time curve

For each direction, report pair count, share and a 95% percentile interval from a bootstrap over packages: 10,000 resamples with replacement, using seed 20261223. Each sampled package contributes all its advisory pairs. Report the combined flip share too. Also give the unbootstrapped number of advisories and packages.

For the t0 cohort, the figure uses days since t0. The event is the first lasting missed or false-alarm flip; both-direction events form a separate cause and contribute to each direction's displayed cumulative share. Withdrawal is a competing event. Open pairs are censored at the pinned final commit time. Use the Aalen-Johansen product-limit estimator and print the number at risk beneath the time axis. Label the chart exploratory. The report states how ties and both-direction events were handled.

## Second database and code evidence

For each flipped pair that has a matching PyPA record at its pinned commit, compare that record's verdict on the same pre-t0 release with the first and later GitHub answers. Count agreement with first, later, both or neither, and missing matches. These databases may share sources and are not fully independent.

The fixed code check in `check.py` inspects linked fix commits and published release archives as data; it never installs, imports or runs a release. Refuse archives with absolute paths, `..` components or links before reading any member. A flipped release is selected next to a later-answer fix boundary with a control release on which both advisory states agree. A code answer is allowed only when the control code agrees with that common verdict. Missing links, unusable boundaries, missing files, conflicting commits and ambiguous line matches give no answer. Preserve commit URLs, source hashes, matched lines and the deciding rule for each answer.

First calibrate on unchanged advisories from the held-out package half. Give per-type counts and 95% Wilson intervals. The check can classify flipped cases only if the point accuracy for both affected and safe answers is at least 90%. Inspect the evidence of every wrong calibration answer and place potential advisory mistakes in a private candidates file without public claims.

For the decision sample, shuffle package names with seed 20261223. Within each package, examine advisories in sorted ID order and take the first case with a code answer until 30 packages/cases are selected. Review each selected evidence record once with the class hidden. If the file or commit does not establish the alleged fix, record a reason, convert that case to no answer, and draw the next eligible case. The class is real correction when code supports the later answer, wrong change when it supports the first answer, and no answer otherwise. Report classes for the sample and all answered pairs, as well as no-answer share by direction. A separate offline manual page is prepared for later review; its answers do not change this run's result.

## Fixed decision rule

GO requires at least 100 PyPI advisories with a flipped verdict and at least 24 of 30 selected cases classified as real corrections. STOP applies if fewer than 40 flipped or fewer than 15 of 30 are real corrections. Otherwise the result is UNCLEAR. If there are fewer than 30 cases with an answer, the result is UNCLEAR. This rule is not changed after inspecting results. No result for npm or Maven is inferred from the exploratory PyPI result.

## Reproduction and checks

Freeze a compact release-date input and the relevant advisory histories with SHA-256 hashes. The offline run reads only those frozen inputs, regenerates results and the figure, and must produce byte-identical outputs twice. Hand-made histories exercise every outcome, delete/re-add, later backport, withdrawal and a reverted change. An independent short implementation recomputes the headline from the frozen inputs without calling the main parser. Check time zones, version parsing, name normalization, one-package concentration, bulk edits and missing releases before reporting the verdict.
