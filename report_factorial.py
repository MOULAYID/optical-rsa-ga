"""Generate the experiment report and paired-effect figure from completed results."""

import argparse
import csv

from analyze_factorial import CONTRASTS, analyze
from benchmark import ROOT


def report(output, seeds):
    summaries, effects = analyze(output, seeds)
    lines = [
        "# Matched operator selection and allocation repair",
        "",
        f"Six stress instances, {seeds} matched seeds per configuration, and 2,624 evaluations per run.",
        "Each run uses one process. Configuration order rotates across seeds. Runtime includes search",
        "and repair, and excludes route preparation and post-run validation.",
        "",
        "Full admission means the search found at least one complete valid allocation.",
        "Hypervolume is zero without a complete allocation and is divided by the pooled",
        "observed hypervolume across all four configurations for each instance.",
        "The reference uses the route-cost upper bound plus one and capacity cap plus one.",
        "",
        "## Configuration summaries",
        "",
        "| Instance | Operator selection | Decoder | Full admission | Median HV | Median seconds |",
        "|---|---|---|---:|---:|---:|",
    ]
    for row in summaries:
        lines.append(
            f"| {row['case']} | {'Q-learning' if row['adaptive'] else 'Uniform'} | "
            f"{'Repair' if row['repair'] else 'Original'} | {row['full_admission_rate']:.0%} | "
            f"{row['median_hv_fraction']:.2%} | {row['median_seconds']:.3f} |"
        )
    lines += [
        "", "## Paired effects", "",
        "Values are left minus right, with pointwise 95% confidence intervals. Admission uses",
        "the paired risk difference and conservative simultaneous bounds for discordant probabilities.",
        "HV and runtime use the median paired difference and distribution-free order-statistic intervals.",
        "Exact two-sided sign tests omit ties. Holm adjustment covers all 72 tests.",
        "Positive admission and HV favor the left configuration. Negative runtime favors the left.",
        "",
        "| Instance | Contrast | Metric | Effect [95% CI] | Holm p |",
        "|---|---|---|---:|---:|",
    ]
    for row in effects:
        lines.append(f"| {row['case']} | {row['contrast']} | {row['metric']} | "
                     f"{row['effect']:.3f} [{row['ci_low']:.3f}, {row['ci_high']:.3f}] | "
                     f"{row['p_holm']:.4g} |")
    lines += [
        "", "## Reproduction", "", "```powershell",
        f"python benchmark_factorial.py --seeds {seeds} --start-seed 2000 --output {output.name}",
        f"python report_factorial.py --seeds {seeds} --results {output.name}",
        "```", "",
        "The seed range overlaps the earlier repair pilot. Results are conditional on these",
        "six instances and this implementation. Runtime depends on the machine and system load.",
        "The raw runs and full inference are in [runs.csv](runs.csv) and [paired_effects.csv](paired_effects.csv).",
        "",
    ]
    (output / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    plot(effects, output)


def plot(effects, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cases = list(dict.fromkeys(row["case"] for row in effects))
    for prefix, contrasts, title in (
        ("operators", CONTRASTS[:2], "Q-learning minus uniform"),
        ("repair", CONTRASTS[2:], "Repair minus original"),
    ):
        fig, axes = plt.subplots(1, 3, figsize=(14, 5), sharey=True, layout="constrained")
        for ax, metric, label in zip(axes, ("admission_pp", "hypervolume_pp", "runtime_ms"),
                                     ("Admission (pp)", "Hypervolume (pp)", "Runtime (ms)")):
            for index, (contrast, _, _) in enumerate(contrasts):
                group = [next(row for row in effects if row["case"] == case and
                              row["contrast"] == contrast and row["metric"] == metric) for case in cases]
                center = [row["effect"] for row in group]
                ax.errorbar(center, [i + (index - 0.5) * 0.22 for i in range(len(cases))],
                            xerr=([max(0, v - row["ci_low"]) for v, row in zip(center, group)],
                                  [max(0, row["ci_high"] - v) for v, row in zip(center, group)]),
                            fmt="o", capsize=3, label=contrast)
            ax.axvline(0, color="gray", linestyle="--", linewidth=1)
            ax.set_xlabel(label)
            ax.set_yticks(range(len(cases)), cases)
            ax.grid(axis="x", alpha=0.25)
        axes[0].invert_yaxis()
        fig.suptitle(f"{title} · pointwise 95% confidence intervals")
        handles, labels = axes[0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="outside lower center", ncols=2)
        fig.savefig(output / f"{prefix}_effects.png", dpi=150)
        plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=type(ROOT), default=ROOT / "results_factorial_100")
    parser.add_argument("--seeds", type=int, default=100)
    args = parser.parse_args()
    report(args.results, args.seeds)
