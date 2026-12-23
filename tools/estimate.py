import argparse
import gzip
import json
from datetime import datetime
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

from estimates import aalen_johansen, age_breakdown, bootstrap_summary, curve_cases
from frozen import content_sha256

ROOT = Path(__file__).resolve().parents[1]
TICKS = [0, 180, 365, 730, 1095, 1460]


def load_inputs(root):
    with gzip.open(
        root / "data/first_last_pairs.jsonl.gz", "rt", encoding="utf-8"
    ) as source:
        rows = [json.loads(line) for line in source]
    with gzip.open(
        root / "data/release_dates.json.gz", "rt", encoding="utf-8"
    ) as source:
        releases = json.load(source)
    config = json.loads(
        (root / "data/analysis_config.json").read_text(encoding="utf-8")
    )
    return rows, releases, config


def render_curve(curve, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    times = curve["times"]
    horizon = max(TICKS[-1], times[-1])
    figure = Figure(figsize=(10, 5.6), dpi=160, facecolor="white")
    chart = figure.add_axes((0.11, 0.25, 0.67, 0.64))
    for key, label, color, shift in (
        ("missed", "safe, then affected", "#1764a8", -0.0006),
        ("false_alarm", "affected, then safe", "#bd542b", 0.0006),
    ):
        values = curve["display"][key]
        chart.step(
            times + [horizon],
            values + [values[-1]],
            where="post",
            color=color,
            linewidth=2.2,
        )
        chart.text(
            horizon + 18,
            values[-1] + shift,
            f"{values[-1]:.1%} {label}",
            color="#222222",
            va="center",
        )
        chart.plot([horizon], [values[-1]], "o", color=color, ms=7, clip_on=False)
    chart.set_xlim(0, horizon)
    chart.set_ylim(0, max(0.02, max(map(max, curve["display"].values())) * 1.12))
    chart.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=1))
    chart.set_title(
        "Share of PyPI advisories whose answer changed for an existing release",
        loc="left",
        pad=14,
    )
    chart.grid(axis="y", alpha=0.25)
    chart.set_axisbelow(True)
    chart.set_xticks(TICKS)
    chart.set_xlabel("days since the first version range")
    for spine in ("top", "right", "left"):
        chart.spines[spine].set_visible(False)
    chart.tick_params(axis="y", length=0)
    for tick in TICKS:
        chart.annotate(
            f"{curve['at_risk'][str(tick)]:,}",
            (tick, 0),
            xycoords=("data", "axes fraction"),
            xytext=(0, -58),
            textcoords="offset points",
            ha="center",
            color="#555555",
        )
    chart.annotate(
        "still\nfollowed",
        (0, 0),
        xycoords="axes fraction",
        xytext=(-26, -58),
        textcoords="offset points",
        ha="right",
        va="center",
        color="#555555",
    )
    figure.savefig(output, dpi=160, metadata={"Software": None})


def build(root, output, figure):
    rows, releases, config = load_inputs(root)
    seed = config["bootstrap_seed"]
    iterations = config["bootstrap_iterations"]
    cutoff = config["github_cutoff_timestamp"]
    cohort_start = int(datetime.fromisoformat(config["cohort_start"]).timestamp())
    all_estimates = bootstrap_summary(rows, iterations=iterations, seed=seed)
    without_bulk = [row for row in rows if not row.get("bulk_dependent")]
    filtered = (
        all_estimates
        if len(without_bulk) == len(rows)
        else bootstrap_summary(without_bulk, iterations=iterations, seed=seed)
    )
    cases = curve_cases(rows, releases, cohort_start, cutoff)
    curve = aalen_johansen(cases, TICKS)
    render_curve(curve, figure)
    result = {
        "source_pin": config["github_pin"],
        "cutoff_timestamp": cutoff,
        "cohort_start": config["cohort_start"],
        "bootstrap_seed": seed,
        "bootstrap_iterations": iterations,
        "all": all_estimates,
        "without_bulk": filtered,
        "age_groups": age_breakdown(rows, cohort_start),
        "bulk_dependent_pairs": len(rows) - len(without_bulk),
        "curve": curve,
        "input_sha256": {
            name: content_sha256(root / "data" / name)
            for name in ("first_last_pairs.jsonl.gz", "release_dates.json.gz")
        },
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=ROOT / "results/a6.json")
    parser.add_argument(
        "--figure", type=Path, default=ROOT / "results/advisory-time-curve.png"
    )
    args = parser.parse_args()
    result = build(args.root, args.output, args.figure)
    print(
        json.dumps(
            {
                "advisories": result["all"]["advisories"],
                "curve_cases": result["curve"]["n"],
            },
            sort_keys=True,
        )
    )
