from collections import Counter, defaultdict
from copy import deepcopy


def apply_review(cases, rejections):
    by_key = {(item["id"], item["package"]): item for item in cases}
    if len(by_key) != len(cases):
        raise ValueError("duplicate code case")
    rejected = {}
    for item in rejections:
        key = (item["id"], item["package"])
        if key in rejected or key not in by_key or by_key[key]["answer"] is None:
            raise ValueError(f"invalid review rejection: {key}")
        if not item["reason"].strip():
            raise ValueError(f"missing review reason: {key}")
        rejected[key] = item["reason"]
    reviewed = deepcopy(cases)
    for item in reviewed:
        key = (item["id"], item["package"])
        if key in rejected:
            item["answer"] = None
            item["class"] = "no_answer"
            item["review_reason"] = rejected[key]
    return reviewed


def summarize_review(cases):
    by_direction = defaultdict(Counter)
    for item in cases:
        by_direction[item["direction"]][item["class"]] += 1
    return {
        "selected_pairs": len(cases),
        "selected_packages": len({item["package"] for item in cases}),
        "answered_pairs": sum(item["answer"] is not None for item in cases),
        "answered_packages": len(
            {item["package"] for item in cases if item["answer"] is not None}
        ),
        "classes": dict(sorted(Counter(item["class"] for item in cases).items())),
        "by_direction": {
            key: dict(sorted(value.items()))
            for key, value in sorted(by_direction.items())
        },
    }
