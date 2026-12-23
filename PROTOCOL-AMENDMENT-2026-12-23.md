# Package identity amendment, 2026-12-23

The protocol says PyPI package names are compared case-insensitively. For PyPI identity, also replace each run of hyphen, underscore or dot with one hyphen after lowercasing, following the Python package-name normalization specification. Preserve every source spelling in the audit data. Use the normalized name for release lookup, package-level sampling, bootstrapping and aggregation.

This clarification follows the pinned source inventory and is fixed before outcome analysis. The inventory had 1,624 distinct lowercase spellings and 1,609 normalized project identities. The difference came from punctuation variants of the same PyPI projects. No version verdict, direction count or decision-sample class had been calculated. The cohort, exclusions, thresholds and decision rule in PROTOCOL.md are unchanged.
