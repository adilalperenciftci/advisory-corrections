from collections import Counter, defaultdict


def class_from_answer(answer, first, later):
    if first == later:
        raise ValueError("selected release did not change verdict")
    if answer is None:
        return "no_answer"
    if answer not in ("affected", "safe"):
        raise ValueError(f"unknown code answer: {answer}")
    affected = answer == "affected"
    if affected == later:
        return "real_correction"
    if affected == first:
        return "wrong_change"
    raise ValueError("code answer matches neither advisory state")


def summarize_case_results(candidates, evidence):
    by_key = {(item["id"], item["package"]): item for item in evidence}
    selected = [item for item in candidates if item["status"] == "selected"]
    if len(by_key) != len(selected):
        raise ValueError("case evidence count mismatch")
    cases = []
    for item in selected:
        key = (item["id"], item["package"])
        observed = by_key[key]
        flipped = item["pick"]["flipped"]
        versions = [row for row in item["vs"] if row[0] == flipped]
        if len(versions) != 1:
            raise ValueError(f"missing selected verdict: {key}")
        _, existed, first, later = versions[0]
        if not existed:
            raise ValueError(f"selected release was not present at t0: {key}")
        direction = "missed" if not first and later else "false_alarm"
        classification = class_from_answer(observed["answer"], first, later)
        cases.append(
            {
                "id": item["id"],
                "package": item["package"],
                "title": item["title"],
                "advisory_url": item["advisory_url"],
                "outcome": item["outcome"],
                "direction": direction,
                "first": first,
                "later": later,
                "pick": item["pick"],
                "refs": item["refs"],
                "releases": item["releases"],
                "answer": observed["answer"],
                "class": classification,
                "evidence": observed["evidence"],
                "error": observed.get("error"),
            }
        )
    cases.sort(key=lambda item: (item["id"], item["package"]))
    direction = defaultdict(Counter)
    for item in cases:
        direction[item["direction"]][item["class"]] += 1
    return {
        "selected_pairs": len(cases),
        "selected_packages": len({item["package"] for item in cases}),
        "answered_pairs": sum(item["answer"] is not None for item in cases),
        "answered_packages": len(
            {item["package"] for item in cases if item["answer"] is not None}
        ),
        "classes": dict(sorted(Counter(item["class"] for item in cases).items())),
        "by_direction": {
            key: dict(sorted(value.items())) for key, value in sorted(direction.items())
        },
        "cases": cases,
    }
