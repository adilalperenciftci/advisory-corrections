import argparse
import gzip
import hashlib
import json
from datetime import datetime
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

from estimates import aalen_johansen, age_breakdown, bootstrap_summary, curve_cases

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
    figure = Figure(figsize=(10, 6), dpi=160, facecolor="white")
    chart = figure.add_axes((0.12, 0.31, 0.83, 0.57))
    for key, label, color in (
        ("missed", "Safe to affected", "#1764a8"),
        ("false_alarm", "Affected to safe", "#bd542b"),
    ):
        values = curve["display"][key]
        chart.step(
            times + [horizon],
            values + [values[-1]],
            where="post",
            color=color,
            linewidth=2.2,
            label=label,
        )
    chart.set_xlim(0, horizon)
    chart.set_ylim(0, max(0.02, max(map(max, curve["display"].values())) * 1.15))
    chart.yaxis.set_major_formatter(PercentFormatter(xmax=1))
    chart.set_ylabel("Cumulative share of advisories")
    chart.set_title(
        "Exploratory: verdict changes after first review", loc="left", pad=14
    )
    chart.grid(axis="y", alpha=0.2)
    chart.legend(loc="upper left", frameon=False)
    chart.tick_params(axis="x", labelbottom=False)

    risk = figure.add_axes((0.12, 0.10, 0.83, 0.12), sharex=chart)
    risk.set_xlim(0, horizon)
    risk.set_ylim(0, 1)
    risk.set_xticks(TICKS)
    risk.set_yticks([])
    risk.set_xlabel("Days since first reviewed range")
    risk.set_ylabel("At risk", rotation=0, labelpad=37, va="center")
    for tick in TICKS:
        risk.text(
            tick, 0.66, str(curve["at_risk"][str(tick)]), ha="center", va="center"
        )
    for spine in ("top", "left", "right"):
        risk.spines[spine].set_visible(False)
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
        "figure_sha256": hashlib.sha256(figure.read_bytes()).hexdigest(),
        "input_sha256": {
            name: hashlib.sha256((root / "data" / name).read_bytes()).hexdigest()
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
                "figure_sha256": result["figure_sha256"],
            },
            sort_keys=True,
        )
    )
