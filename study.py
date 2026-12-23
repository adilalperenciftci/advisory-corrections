import re
from datetime import UTC, datetime

from packaging.version import InvalidVersion, Version

SECONDS_IN_WEEK = 7 * 24 * 60 * 60


class InvalidBound(ValueError):
    def __init__(self, value: str):
        self.value = value
        super().__init__(f"invalid PEP 440 bound: {value}")


def canonical_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def bound(value: str) -> Version:
    try:
        return Version(value.strip())
    except InvalidVersion as error:
        raise InvalidBound(value) from error


def _range_contains(events: list[dict], last: str | None, version: Version) -> bool:
    if not events:
        raise InvalidBound("<empty range>")
    has_end = any(
        ("fixed" in event or "last_affected" in event) and next(iter(event.values()))
        for event in events
    )
    active = False
    lower = None
    matched = False
    for event in events:
        if len(event) != 1:
            raise InvalidBound(str(event))
        kind, value = next(iter(event.items()))
        if kind == "introduced":
            if active:
                raise InvalidBound(str(event))
            lower = None if value in ("0", "0.0.0") else bound(value)
            active = True
        elif kind in ("fixed", "limit", "last_affected"):
            if value == "":
                continue
            if not active:
                raise InvalidBound(str(event))
            upper = bound(value)
            before_end = (
                version <= upper if kind == "last_affected" else version < upper
            )
            matched |= (lower is None or lower <= version) and before_end
            active = False
        else:
            raise InvalidBound(str(event))
    if active:
        within = lower is None or lower <= version
        if last and not has_end:
            compact = last.replace(" ", "")
            match = re.fullmatch(r"(<=|<)(.+)", compact)
            if match is None:
                raise InvalidBound(last)
            upper = bound(match[2])
            within &= version <= upper if match[1] == "<=" else version < upper
        matched |= within
    return matched


def is_affected(entry: dict, version: Version) -> bool:
    matched = False
    for value in entry.get("versions") or []:
        matched |= version == bound(value)
    last = (entry.get("database_specific") or {}).get(
        "last_known_affected_version_range"
    )
    for item in entry.get("ranges") or []:
        if item.get("type") == "ECOSYSTEM":
            matched |= _range_contains(item["events"], last, version)
    return matched


def package_parts(advisory: dict, package: str) -> list[dict]:
    return [
        entry
        for entry in advisory.get("affected") or []
        if entry.get("package", {}).get("ecosystem") == "PyPI"
        and canonical_name(entry["package"]["name"]) == package
    ]


def advisory_verdict(advisory: dict, package: str, version: Version) -> bool | None:
    parts = package_parts(advisory, package)
    if not parts:
        return None
    matched = False
    for part in parts:
        matched |= is_affected(part, version)
    return matched


def stable_releases(releases: list[dict]) -> list[tuple[Version, dict]]:
    stable = []
    for item in releases:
        try:
            version = Version(item["version"])
        except InvalidVersion:
            continue
        if not version.is_prerelease and not version.is_devrelease:
            stable.append((version, item))
    return sorted(stable, key=lambda pair: (pair[0], pair[1]["version"]))


def _cwe_excluded(advisory: dict) -> bool:
    return "CWE-506" in (advisory.get("database_specific") or {}).get("cwe_ids", [])


def compare_pair(history: list[dict], releases: list[dict], package: str) -> dict:
    package = canonical_name(package)
    first_index = next(
        (
            index
            for index, revision in enumerate(history)
            if revision["advisory"]
            and any(
                part.get("ranges")
                for part in package_parts(revision["advisory"], package)
            )
        ),
        None,
    )
    if first_index is None:
        return {"status": "no_range", "package": package}
    first = history[first_index]
    final = next(
        (item for item in reversed(history) if item["advisory"] is not None), None
    )
    advisory_id = first["advisory"].get("id")
    common = {
        "id": advisory_id,
        "package": package,
        "t0": first["time"],
        "first_commit": first["commit"],
    }
    if final is None or not package_parts(final["advisory"], package):
        return dict(common, status="package_removed")
    present = [item for item in history[first_index:] if item["advisory"] is not None]
    withdrawn = next(
        (item["time"] for item in present if item["advisory"].get("withdrawn")), None
    )
    if withdrawn is not None:
        return dict(common, status="withdrawn", withdrawal_time=withdrawn)
    if any(_cwe_excluded(item["advisory"]) for item in present):
        return dict(common, status="cwe_excluded")
    if not releases:
        return dict(common, status="missing_releases")

    cutoff = datetime.fromtimestamp(first["time"], tz=UTC)
    candidates = [
        (version, item)
        for version, item in stable_releases(releases)
        if datetime.fromisoformat(item["first_upload"]) <= cutoff
    ]
    if not candidates:
        return dict(common, status="no_prior_releases")
    names = [item["version"] for _, item in candidates]
    first_values = {
        item["version"]: advisory_verdict(first["advisory"], package, version)
        for version, item in candidates
    }
    final_values = {
        item["version"]: advisory_verdict(final["advisory"], package, version)
        for version, item in candidates
    }
    flips = [
        {"version": name, "first": first_values[name], "later": final_values[name]}
        for name in names
        if first_values[name] != final_values[name]
    ]
    missed = any(not item["first"] and item["later"] for item in flips)
    alarm = any(item["first"] and not item["later"] for item in flips)
    outcome = (
        "both"
        if missed and alarm
        else "missed"
        if missed
        else "false_alarm"
        if alarm
        else "none"
    )

    previous = first_values
    changes = []
    delete_readds = 0
    deleted = False
    reverted = False
    previous_changes = {}
    package_removals = 0
    for revision in history[first_index + 1 :]:
        state = revision["advisory"]
        if state is None:
            deleted = True
            continue
        if deleted:
            delete_readds += 1
            deleted = False
        if not package_parts(state, package):
            package_removals += 1
            continue
        current = {
            item["version"]: advisory_verdict(state, package, version)
            for version, item in candidates
        }
        for name in names:
            if current[name] == previous[name]:
                continue
            old = previous[name]
            prior = previous_changes.get(name)
            if (
                prior
                and current[name] == prior[1]
                and 0 <= revision["time"] - prior[0] <= SECONDS_IN_WEEK
            ):
                reverted = True
            changes.append(
                {
                    "commit": revision["commit"],
                    "time": revision["time"],
                    "version": name,
                    "first": old,
                    "later": current[name],
                }
            )
            previous_changes[name] = (revision["time"], old)
        previous = current
    lasting = {}
    for item in flips:
        transition = next(
            change
            for change in reversed(changes)
            if change["version"] == item["version"]
        )
        lasting[item["version"]] = {
            "commit": transition["commit"],
            "time": transition["time"],
        }
    return dict(
        common,
        status="eligible",
        final_commit=final["commit"],
        candidate_versions=names,
        outcome=outcome,
        flipped=flips,
        changes=changes,
        lasting=lasting,
        delete_readds=delete_readds,
        package_removals=package_removals,
        reverted_within_7_days=reverted,
    )
