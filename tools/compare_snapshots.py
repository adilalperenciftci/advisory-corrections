import collections
import json
from pathlib import Path


def signature(advisory: dict) -> tuple[tuple[str, str, str], ...]:
    parts = set()
    for affected in advisory.get("affected") or []:
        package = affected["package"]
        ecosystem, name = package["ecosystem"], package["name"].lower()
        upper = (affected.get("database_specific") or {}).get(
            "last_known_affected_version_range"
        )
        for item in affected.get("ranges") or []:
            events = []
            for event in item["events"]:
                kind, version = next(iter(event.items()))
                events.append((kind, "0" if version in ("0", "0.0.0") else version))
            if upper and not any(
                kind in ("fixed", "last_affected") for kind, _ in events
            ):
                events.append(("last_known", upper.replace(" ", "")))
            parts.add((ecosystem, name, json.dumps(events, separators=(",", ":"))))
        for version in affected.get("versions") or []:
            parts.add(
                (
                    ecosystem,
                    name,
                    json.dumps([["version", version]], separators=(",", ":")),
                )
            )
    return tuple(sorted(parts))


def compare(old_root: Path, new_root: Path) -> dict[str, int]:
    new_paths = {path.stem: path for path in new_root.rglob("*.json")}
    totals = collections.Counter()
    for old_path in old_root.rglob("*.json"):
        new_path = new_paths.get(old_path.stem)
        if new_path is None:
            continue
        old = json.loads(old_path.read_text(encoding="utf-8"))
        if old.get("withdrawn"):
            continue
        new = json.loads(new_path.read_text(encoding="utf-8"))
        before, after = signature(old), signature(new)
        totals["eligible"] += 1
        if any(ecosystem == "PyPI" for ecosystem, _, _ in before):
            totals["pypi"] += 1
        if before != after:
            totals["changed"] += 1
            if any(ecosystem == "PyPI" for ecosystem, _, _ in before):
                totals["pypi_changed"] += 1
    return dict(totals)


if __name__ == "__main__":
    print(json.dumps(compare(Path("g0"), Path("g1")), sort_keys=True))
