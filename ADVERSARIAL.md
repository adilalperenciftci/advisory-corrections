# Adversarial checks

These checks probe ways the exploratory PyPI estimate could be wrong. The measured sensitivity values are in [results/a11.json](results/a11.json); the synthetic cases are in `tests/test_adversarial.py`.

1. Upload time zones. A release uploaded at the first review instant qualifies, while one uploaded a second later does not. The boundary test uses different UTC offsets. The frozen release file stores the earliest upload instant in UTC.
2. Version parsing. Prereleases, development releases and invalid PEP 440 names are excluded from the stable release set. An epoch and a post release remain valid. Invalid advisory bounds are excluded by advisory ID and listed in the first/last counts.
3. Package identity. Hyphen, underscore and dot variants normalize to the same project. A name that denotes another project is tracked as a package removal or addition, outside the range correction estimate. Unrecorded project aliases can still split a history.
4. Project concentration. The audit recounts distinct advisory IDs by project, reports the largest project and recomputes the share after omitting it. The package bootstrap in `results/a6.json` treats advisories within a project as a cluster. These checks cannot make the PyPI sample representative of all ecosystems.
5. Bulk edits. An independent pass groups verdict changes by commit and advisory ID, then checks the pre-set bulk threshold against the main result. The largest observed commit and any qualifying commits are in `results/a11.json`.
6. Deleted releases. A missing project or a release with no files cannot be classified as safe by the pair reader. The frozen PyPI response records empty version keys and missing project endpoints. It cannot reveal releases deleted before the fetch, so their count and effect remain unknown.
7. Agreement with an earlier study. Yavas, Mead and Chen followed the release each advisory first named as the fix and published 13 PyPI cases that were later listed as affected. `tools/build_details.py` looks up each case by advisory, package and version. All 13 are among the changes found here.

`tools/independent_headline.py` reads the frozen source blobs, history and release dates without importing the main verdict or aggregation modules. Its advisory count, project count, cohort count and invalid-bound IDs must match `data/first_last_counts.json` before the audit result is written.
