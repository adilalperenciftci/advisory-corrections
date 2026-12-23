"""Recount first-to-final flips directly from the frozen source records."""

import gzip
import json
import re
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from packaging.version import InvalidVersion, Version

ROOT = Path(__file__).resolve().parents[1]


def name_key(name):
    return re.sub("[-_.]+", "-", name).lower()


def matching_parts(advisory, name):
    return [
        part
        for part in advisory.get("affected") or []
        if part.get("package", {}).get("ecosystem") == "PyPI"
        and name_key(part["package"]["name"]) == name
    ]


def contains(part, candidate):
    answer = False
    for raw in part.get("versions") or []:
        answer |= candidate == Version(raw)
    for item in part.get("ranges") or []:
        if item.get("type") != "ECOSYSTEM":
            continue
        open_at = None
        active = False
        events = item["events"]
        has_end = any(
            (
                ("fixed" in event or "last_affected" in event)
                and next(iter(event.values()))
            )
            for event in events
        )
        for event in events:
            kind, raw = next(iter(event.items()))
            if kind == "introduced":
                if active:
                    raise ValueError(event)
                open_at = None if raw in ("0", "0.0.0") else Version(raw)
                active = True
            elif kind in ("fixed", "last_affected", "limit"):
                if raw == "":
                    continue
                if not active:
                    raise ValueError(event)
                end = Version(raw)
                answer |= (open_at is None or open_at <= candidate) and (
                    candidate <= end if kind == "last_affected" else candidate < end
                )
                active = False
            else:
                raise ValueError(event)
        if active:
            at_or_after = open_at is None or open_at <= candidate
            last = (part.get("database_specific") or {}).get(
                "last_known_affected_version_range"
            )
            if last and not has_end:
                match = re.fullmatch(r"(<=|<)\s*(.+)", last)
                if not match:
                    raise ValueError(last)
                end = Version(match[2])
                at_or_after &= candidate <= end if match[1] == "<=" else candidate < end
            answer |= at_or_after
    return answer


def verdict(advisory, name, candidate):
    answer = False
    for part in matching_parts(advisory, name):
        answer |= contains(part, candidate)
    return answer


def load():
    with gzip.open(ROOT / "data/blobs.jsonl.gz", "rt", encoding="utf-8") as source:
        blobs = {
            row["sha"]: row["advisory"] for line in source if (row := json.loads(line))
        }
    histories = defaultdict(list)
    with gzip.open(
        ROOT / "data/history_events.jsonl.gz", "rt", encoding="utf-8"
    ) as source:
        for line in source:
            event = json.loads(line)
            revisions = histories[event["id"]]
            state = (event["time"], blobs[event["blob"]] if event["blob"] else None)
            if (
                revisions
                and revisions[-1][0] == event["time"]
                and event["commit"] == revisions[-1][2]
            ):
                revisions[-1] = (*state, event["commit"])
            else:
                revisions.append((*state, event["commit"]))
    with gzip.open(
        ROOT / "data/release_dates.json.gz", "rt", encoding="utf-8"
    ) as source:
        releases = json.load(source)
    return histories, releases


def main():
    histories, releases = load()
    flipped = set()
    packages = set()
    newer = set()
    cohort = set()
    invalid = set()
    candidates = []
    for advisory_id, history in histories.items():
        final = next(state for _, state, _ in reversed(history) if state is not None)
        names = {
            name_key(part["package"]["name"])
            for part in final.get("affected") or []
            if part.get("package", {}).get("ecosystem") == "PyPI"
        }
        for name in names:
            first_index = next(
                (
                    index
                    for index, (_, state, _) in enumerate(history)
                    if state is not None
                    and any(part.get("ranges") for part in matching_parts(state, name))
                ),
                None,
            )
            if first_index is None:
                continue
            start = history[first_index][0]
            if start >= 1646092800:
                cohort.add(advisory_id)
            active = [
                state for _, state, _ in history[first_index:] if state is not None
            ]
            if any(
                state.get("withdrawn")
                or "CWE-506"
                in (state.get("database_specific") or {}).get("cwe_ids", [])
                for state in active
            ):
                continue
            prior = []
            for item in releases.get(name, []):
                try:
                    parsed = Version(item["version"])
                except InvalidVersion:
                    continue
                if parsed.is_prerelease or parsed.is_devrelease:
                    continue
                if datetime.fromisoformat(
                    item["first_upload"]
                ) <= datetime.fromtimestamp(start, tz=UTC):
                    prior.append(parsed)
            if not prior:
                continue
            try:
                before = [
                    verdict(history[first_index][1], name, version) for version in prior
                ]
                after = [verdict(final, name, version) for version in prior]
                for state in active[1:]:
                    if matching_parts(state, name):
                        for version in prior:
                            verdict(state, name, version)
            except (InvalidVersion, ValueError):
                invalid.add(advisory_id)
                continue
            candidates.append((advisory_id, name, start, before != after))
    for advisory_id, name, start, changed in candidates:
        if advisory_id in invalid or not changed:
            continue
        flipped.add(advisory_id)
        packages.add(name)
        if start >= 1646092800:
            newer.add(advisory_id)
    print(
        json.dumps(
            {
                "flipped_advisories": len(flipped),
                "flipped_packages": len(packages),
                "newer_flipped_advisories": len(newer),
                "newer_pypi_advisories": len(cohort),
                "invalid_advisories": sorted(invalid),
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
