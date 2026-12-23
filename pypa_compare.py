from packaging.version import InvalidVersion, Version

from study import InvalidBound, advisory_verdict, canonical_name, package_parts


def find_matches(github_advisory, package, records):
    package = canonical_name(package)
    github_id = github_advisory["id"].upper()
    identities = {github_id}
    identities.update(
        str(value).upper() for value in github_advisory.get("aliases") or []
    )
    direct = []
    shared = []
    for record in records:
        advisory = record["advisory"]
        if not package_parts(advisory, package):
            continue
        aliases = {str(advisory["id"]).upper()}
        aliases.update(str(value).upper() for value in advisory.get("aliases") or [])
        if github_id in aliases:
            direct.append(record)
        elif identities & aliases:
            shared.append(record)
    return sorted(direct or shared, key=lambda item: item["path"])


def _string_bounds(advisory):
    affected = []
    for entry in advisory.get("affected") or []:
        item = dict(entry)
        item["versions"] = [str(value) for value in entry.get("versions") or []]
        item["ranges"] = [
            {
                **range_item,
                "events": [
                    {kind: str(value) for kind, value in event.items()}
                    for event in range_item.get("events") or []
                ],
            }
            for range_item in entry.get("ranges") or []
        ]
        affected.append(item)
    return {**advisory, "affected": affected}


def classify_record(flips, package, record):
    advisory = record["advisory"]
    if advisory.get("withdrawn"):
        return {"class": "withdrawn", "versions": []}
    if not package_parts(advisory, canonical_name(package)):
        return {"class": "no_package", "versions": []}
    advisory = _string_bounds(advisory)
    versions = []
    try:
        for item in flips:
            answer = advisory_verdict(advisory, package, Version(item["version"]))
            versions.append(
                {
                    "version": item["version"],
                    "first": item["first"],
                    "later": item["later"],
                    "pypa": answer,
                }
            )
    except (InvalidBound, InvalidVersion, TypeError, ValueError) as error:
        return {"class": "unusable", "error": str(error), "versions": versions}
    if not versions:
        return {"class": "no_flip", "versions": []}
    if all(item["pypa"] == item["first"] for item in versions):
        status = "first"
    elif all(item["pypa"] == item["later"] for item in versions):
        status = "later"
    elif any(item["pypa"] == item["first"] for item in versions) and any(
        item["pypa"] == item["later"] for item in versions
    ):
        status = "both"
    else:
        status = "neither"
    return {"class": status, "versions": versions}
