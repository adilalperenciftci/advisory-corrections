import random
from collections import defaultdict


def select_sample(cases, seed, target, rejected=()):
    excluded = set(rejected)
    grouped = defaultdict(list)
    for item in cases:
        if item["answer"] is not None:
            grouped[item["package"]].append(item)
    packages = sorted(grouped)
    random.Random(seed).shuffle(packages)
    selected = []
    for package in packages:
        eligible = [
            item
            for item in grouped[package]
            if (item["id"], item["package"]) not in excluded
        ]
        if eligible:
            selected.append(min(eligible, key=lambda item: item["id"]))
        if len(selected) == target:
            break
    return selected
