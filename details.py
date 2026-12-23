from collections import defaultdict
from statistics import median

from packaging.version import Version

from study import bound

DAY = 24 * 60 * 60


def waits(rows: list[dict]) -> dict:
    """Days from the first range to the edit that gave a release the answer it has today.

    An advisory counts once per direction, with its earliest such edit.
    """
    days = {"missed": defaultdict(list), "false_alarm": defaultdict(list)}
    for row in rows:
        if row["status"] != "eligible":
            continue
        for item in row["flipped"]:
            kind = "false_alarm" if item["first"] else "missed"
            changed = row["lasting"][item["version"]]["time"]
            days[kind][row["id"]].append((changed - row["t0"]) / DAY)
    result = {}
    for kind, by_advisory in days.items():
        values = sorted(min(items) for items in by_advisory.values())
        result[kind] = {
            "advisories": len(values),
            "median_days": int(median(values)) if values else None,
            "max_days": int(values[-1]) if values else None,
            "over_90_days": sum(value > 90 for value in values),
            "over_365_days": sum(value > 365 for value in values),
        }
    return result


def range_text(parts: list[dict]) -> str:
    """OSV events of one package as a readable range."""
    pieces = []
    for part in parts:
        for item in part.get("ranges") or []:
            lower = None
            for event in item["events"]:
                kind, value = next(iter(event.items()))
                if kind == "introduced":
                    lower = value
                    continue
                sign = "<=" if kind == "last_affected" else "<"
                start = "" if lower in (None, "0") else f">= {lower}, "
                pieces.append(f"{start}{sign} {value}")
                lower = None
            if lower is not None:
                pieces.append("all versions" if lower == "0" else f">= {lower}")
    return " or ".join(pieces)


def named_fixes(parts: list[dict]) -> set[Version]:
    """Releases the record gives as the fix."""
    return {
        bound(event["fixed"])
        for part in parts
        for item in part.get("ranges") or []
        if item.get("type") == "ECOSYSTEM"
        for event in item["events"]
        if event.get("fixed")
    }


def fix_counts(missed: list[dict]) -> dict:
    """Split the advisories with a safe to affected change by the fix named at first.

    Each item holds an advisory id, the fixes its first record named for the package
    and the releases that changed.
    """
    fixes = defaultdict(set)
    changed = defaultdict(bool)
    for item in missed:
        fixes[item["id"]] |= item["fixes"]
        changed[item["id"]] |= not item["fixes"].isdisjoint(item["releases"])
    return {
        "advisories": len(fixes),
        "named_fix_changed": sum(changed.values()),
        "other_release": sum(not value for value in changed.values()),
        "no_fix_named": sum(not value for value in fixes.values()),
    }
