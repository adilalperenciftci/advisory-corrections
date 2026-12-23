# Data

| files | source | license |
|---|---|---|
| `blobs.jsonl.gz`, `history_events.jsonl.gz`, `reference_snapshots.jsonl.gz` | [GitHub Advisory Database](https://github.com/github/advisory-database), history up to commit `2aa26424b391f0b77b978c3f34e23236e675d928` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `pypa_records.jsonl.gz` | [PyPA Advisory Database](https://github.com/pypa/advisory-database), commit `34d86a00a1325e2fd8686c5223100b085027bc21` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `named_fix_study.json` | the PyPI cases of [advisory-reversals](https://github.com/cemildocuments/advisory-reversals) by Yavas, Mead and Chen, commit `3414d6123206353eab5cb2dd4ead0cc0db161e4b` | MIT |
| `release_dates.json.gz` | JSON API of [PyPI](https://pypi.org): version, first upload time and yanked flag, fetched on 23 December 2026 | facts from a public index |

Changes: `blobs.jsonl.gz` holds every revision of the reviewed advisories that name a PyPI package, one JSON record per line. `reference_snapshots.jsonl.gz` holds the reviewed advisories of two dates that the reader check needs. `pypa_records.jsonl.gz` holds the records of packages with a changed answer. The records themselves were not edited.

The other files are computed from these: `first_last_pairs.jsonl.gz` has one line per advisory and package with the first and the current answer for each release, `first_last_counts.json` the totals. The `a8_*` files hold the selection, the raw calibration answers and the line counts of the code check. No package source code is included.
