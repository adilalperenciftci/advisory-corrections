import random
from collections import Counter, defaultdict
from datetime import UTC, datetime

from packaging.version import InvalidVersion, Version

CAUSES = ("missed", "false_alarm", "both", "withdrawn")
METRICS = ("missed", "false_alarm", "both", "any")
DAY = 86400


def _combine(outcomes):
    kinds = set(outcomes)
    missed = "missed" in kinds or "both" in kinds
    alarm = "false_alarm" in kinds or "both" in kinds
    if missed and alarm:
        return "both"
    if missed:
        return "missed"
    if alarm:
        return "false_alarm"
    return "none"


def _percentile(values, fraction):
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def _cluster_summary(records, iterations, seed):
    clusters = defaultdict(Counter)
    for package, outcome in records:
        cluster = clusters[package]
        cluster["denominator"] += 1
        cluster["missed"] += outcome in ("missed", "both")
        cluster["false_alarm"] += outcome in ("false_alarm", "both")
        cluster["both"] += outcome == "both"
        cluster["any"] += outcome != "none"
    rows = [clusters[package] for package in sorted(clusters)]
    total = sum((row["denominator"] for row in rows), 0)
    point = {key: sum(row[key] for row in rows) for key in METRICS}
    samples = {key: [] for key in METRICS}
    if rows:
        rng = random.Random(seed)
        for _ in range(iterations):
            drawn = rng.choices(rows, k=len(rows))
            denominator = sum(row["denominator"] for row in drawn)
            for key in METRICS:
                samples[key].append(sum(row[key] for row in drawn) / denominator)
    return {
        "denominator": total,
        "packages": len(rows),
        "metrics": {
            key: {
                "count": point[key],
                "share": point[key] / total if total else 0,
                "ci95": [
                    _percentile(samples[key], 0.025),
                    _percentile(samples[key], 0.975),
                ]
                if samples[key]
                else [0, 0],
            }
            for key in METRICS
        },
    }


def bootstrap_summary(rows, iterations=10000, seed=20261223):
    if iterations < 1:
        raise ValueError("bootstrap iterations must be positive")
    eligible = [row for row in rows if row["status"] == "eligible"]
    grouped = defaultdict(list)
    for row in eligible:
        grouped[row["id"]].append(row)
    advisory_records = [
        (
            min(row["package"] for row in group),
            _combine(row["outcome"] for row in group),
        )
        for _, group in sorted(grouped.items())
    ]
    pair_records = [(row["package"], row["outcome"]) for row in eligible]
    return {
        "advisories": _cluster_summary(advisory_records, iterations, seed),
        "pairs": _cluster_summary(pair_records, iterations, seed),
    }


def age_breakdown(rows, cohort_start):
    grouped = defaultdict(list)
    for row in rows:
        if row["status"] == "eligible":
            grouped[row["id"]].append(row)
    result = {
        "older": Counter(),
        "newer": Counter(),
        "mixed_start_advisories": 0,
    }
    for group in grouped.values():
        starts = [row["t0"] for row in group]
        cohort = "older" if min(starts) < cohort_start else "newer"
        result["mixed_start_advisories"] += min(starts) < cohort_start <= max(starts)
        result[cohort]["advisories"] += 1
        outcome = _combine(row["outcome"] for row in group)
        result[cohort]["flipped"] += outcome != "none"
        result[cohort]["missed"] += outcome in ("missed", "both")
        result[cohort]["false_alarm"] += outcome in ("false_alarm", "both")
        result[cohort]["both"] += outcome == "both"
    return {
        key: dict(value) if isinstance(value, Counter) else value
        for key, value in result.items()
    }


def _prior_release(items, t0):
    cutoff = datetime.fromtimestamp(t0, tz=UTC)
    for item in items:
        try:
            version = Version(item["version"])
        except InvalidVersion:
            continue
        if (
            not version.is_prerelease
            and not version.is_devrelease
            and datetime.fromisoformat(item["first_upload"]) <= cutoff
        ):
            return True
    return False


def curve_cases(rows, releases, cohort_start, cutoff):
    groups = defaultdict(list)
    for row in rows:
        if row["status"] == "eligible" or (
            row["status"] == "withdrawn"
            and _prior_release(releases.get(row["package"], []), row["t0"])
        ):
            groups[row["id"]].append(row)
    cases = []
    for advisory_id, group in sorted(groups.items()):
        t0 = min(row["t0"] for row in group)
        if t0 < cohort_start:
            continue
        withdrawn = [row for row in group if row["status"] == "withdrawn"]
        if withdrawn:
            cause = "withdrawn"
            at = min(row["withdrawal_time"] for row in withdrawn)
        else:
            cause = _combine(row["outcome"] for row in group)
            if cause == "none":
                cause = "censored"
                at = cutoff
            else:
                times = [
                    change["time"]
                    for row in group
                    for change in row["lasting"].values()
                ]
                if not times:
                    raise ValueError(f"missing lasting change: {advisory_id}")
                at = min(times)
        if not t0 <= at <= cutoff:
            raise ValueError(f"event outside observation window: {advisory_id}")
        cases.append(
            {
                "id": advisory_id,
                "t0": t0,
                "duration_days": (at - t0) / DAY,
                "cause": cause,
            }
        )
    return cases


def aalen_johansen(cases, ticks):
    times = [0]
    cumulative = {cause: [0] for cause in CAUSES}
    running = {cause: 0.0 for cause in CAUSES}
    survival = 1.0
    events = defaultdict(Counter)
    for case in cases:
        if case["cause"] != "censored":
            events[case["duration_days"]][case["cause"]] += 1
    for time in sorted(events):
        at_risk = sum(case["duration_days"] >= time for case in cases)
        if not at_risk:
            raise ValueError("event without cases at risk")
        causes = events[time]
        before = survival
        for cause in CAUSES:
            running[cause] += before * causes[cause] / at_risk
            cumulative[cause].append(running[cause])
        survival *= 1 - sum(causes.values()) / at_risk
        times.append(time)
    return {
        "n": len(cases),
        "times": times,
        "cumulative": cumulative,
        "display": {
            "missed": [
                left + both
                for left, both in zip(cumulative["missed"], cumulative["both"])
            ],
            "false_alarm": [
                left + both
                for left, both in zip(cumulative["false_alarm"], cumulative["both"])
            ],
        },
        "at_risk": {
            str(tick): sum(case["duration_days"] >= tick for case in cases)
            for tick in ticks
        },
        "event_counts": dict(Counter(case["cause"] for case in cases)),
    }
