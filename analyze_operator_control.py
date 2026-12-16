"""Paired inference for the Q-learning versus uniform operator experiment."""

import argparse
import csv
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from statistics import median

from scipy.stats import binom, binomtest

DEFAULT_RESULTS = Path(__file__).resolve().parent / "results_operator_control"
CONFIDENCE = 0.95
METRIC_LABELS = {
    "full_admission": "Full admission difference (percentage points)",
    "hypervolume": "Hypervolume difference (percentage points)",
    "runtime": "Runtime difference (ms)",
}


def median_interval(values, confidence=CONFIDENCE):
    """Conservative distribution-free median interval from order statistics."""
    ordered = sorted(values)
    n = len(ordered)
    interval = (float("-inf"), float("inf"), 1.0)
    for k in range(1, (n + 1) // 2 + 1):
        coverage = 1 - 2 * binom.cdf(k - 1, n, 0.5)
        if coverage < confidence:
            break
        interval = (ordered[k - 1], ordered[n - k], float(coverage))
    return interval


def paired_effect(values, scale):
    positive = sum(value > 0 for value in values)
    negative = sum(value < 0 for value in values)
    count = positive + negative
    test = binomtest(positive, count, 0.5) if count else None
    direction_interval = test.proportion_ci(confidence_level=CONFIDENCE) if test else None
    low, high, coverage = median_interval(values)
    effect = median(values) * scale
    return dict(
        pairs=len(values), positive=positive, negative=negative, ties=len(values) - count,
        effect_estimator="paired median", effect=effect,
        median_difference=effect, ci_low=low * scale, ci_high=high * scale,
        ci_coverage=coverage, positive_fraction_non_ties=positive / count if count else "",
        positive_fraction_ci_low=direction_interval.low if direction_interval is not None else "",
        positive_fraction_ci_high=direction_interval.high if direction_interval is not None else "",
        p_exact=test.pvalue if test else 1.0,
    )


def paired_admission_effect(values):
    """Risk difference with conservative simultaneous bounds for discordant outcomes."""
    result = paired_effect(values, 100)
    n = len(values)
    confidence_per_probability = 1 - (1 - CONFIDENCE) / 2
    win, loss = (
        binomtest(result[key], n).proportion_ci(confidence_level=confidence_per_probability)
        for key in ("positive", "negative")
    )
    result.update(
        effect_estimator="paired risk difference",
        effect=100 * (result["positive"] - result["negative"]) / n,
        median_difference="", ci_low=100 * (win.low - loss.high),
        ci_high=100 * (win.high - loss.low), ci_coverage=CONFIDENCE,
    )
    return result


def holm_adjust(p_values):
    adjusted = [0.0] * len(p_values)
    running_max = 0.0
    for rank, index in enumerate(sorted(range(len(p_values)), key=p_values.__getitem__)):
        running_max = max(running_max, p_values[index] * (len(p_values) - rank))
        adjusted[index] = min(1.0, running_max)
    return adjusted


def analyze(results, include_admission=False):
    denominators = {}
    with (results / "comparison.csv").open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            case = row["case"]
            denominator = int(row["pooled_hypervolume"])
            if denominator <= 0 or denominators.setdefault(case, denominator) != denominator:
                raise ValueError(f"{case}: inconsistent or invalid pooled hypervolume")

    pairs = defaultdict(dict)
    with (results / "paired.csv").open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            case, seed = row["case"], int(row["seed"])
            if seed in pairs[case]:
                raise ValueError(f"{case}: duplicate paired seed {seed}")
            seconds = Decimal(row["adaptive_seconds"]) - Decimal(row["uniform_seconds"])
            observation = int(row["hypervolume_delta"]), int(seconds * 1_000_000)
            if include_admission:
                adaptive, uniform = (int(row[key]) for key in (
                    "adaptive_full_admission", "uniform_full_admission"
                ))
                if adaptive not in (0, 1) or uniform not in (0, 1):
                    raise ValueError(f"{case}: invalid full-admission flag for seed {seed}")
                observation += (adaptive - uniform,)
            pairs[case][seed] = observation
    if not pairs or pairs.keys() != denominators.keys():
        raise ValueError("Paired cases and benchmark summaries differ")

    effects = []
    for case, observations in pairs.items():
        hypervolume, runtime, *admission = zip(*observations.values())
        if include_admission:
            effects.append(dict(case=case, metric="full_admission", unit="percentage points",
                                **paired_admission_effect(admission[0])))
        effects.append(dict(case=case, metric="hypervolume", unit="percentage points",
                            **paired_effect(hypervolume, 100 / denominators[case])))
        effects.append(dict(case=case, metric="runtime", unit="milliseconds",
                            **paired_effect(runtime, 0.001)))
    for row, adjusted in zip(effects, holm_adjust([row["p_exact"] for row in effects])):
        row["p_holm"] = adjusted
    return effects


def plot_effects(effects, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    metrics = tuple(dict.fromkeys(row["metric"] for row in effects))
    figure, axes = plt.subplots(1, len(metrics), figsize=(5 * len(metrics), 4),
                                sharey=True, layout="constrained")
    for ax, metric, color in zip(axes, metrics, ("#258469", "#124e83", "#7954a0")):
        rows = [row for row in effects if row["metric"] == metric]
        center = [row["effect"] for row in rows]
        below = [value - row["ci_low"] for value, row in zip(center, rows)]
        above = [row["ci_high"] - value for value, row in zip(center, rows)]
        ax.axvline(0, color="0.5", linestyle="--", linewidth=1)
        ax.errorbar(center, range(len(rows)), xerr=(below, above), fmt="o", capsize=4, color=color)
        ax.set_yticks(range(len(rows)), [row["case"] for row in rows])
        ax.set_xlabel(METRIC_LABELS[metric])
        ax.grid(axis="x", alpha=0.25)
    axes[0].invert_yaxis()
    figure.suptitle("Q-learning minus uniform selection, with pointwise 95% confidence intervals")
    figure.savefig(path, dpi=170)
    plt.close(figure)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--full-admission", action="store_true", help="Include paired admission rates")
    args = parser.parse_args()
    effects = analyze(args.results, include_admission=args.full_admission)
    with (args.results / "significance.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(effects[0]))
        writer.writeheader()
        writer.writerows(effects)
    plot_effects(effects, args.results / "paired_effects.png")
    for row in effects:
        print(f"{row['case']:12} {row['metric']:14} {row['effect']:8.3f} "
              f"[{row['ci_low']:8.3f}, {row['ci_high']:8.3f}] "
              f"p={row['p_exact']:.4f} Holm={row['p_holm']:.4f} "
              f"(+/-/0 {row['positive']}/{row['negative']}/{row['ties']})")
