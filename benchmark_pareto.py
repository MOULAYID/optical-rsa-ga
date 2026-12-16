"""Benchmark NSGA-II operator policies and matched-budget random search."""

import argparse
import json
from dataclasses import replace
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter

from benchmark import CASES, ROOT, cut_bound, write_rows
from pareto_rsa import (
    archive_solution, hypervolume, multiobjective_routes, routing_cost, search, verify_front,
)
from rsa import Assignment, decode, read_instance, validate

METHODS = ("nsga2", "random")
METHOD_LABELS = {
    "nsga2": "Fixed NSGA-II", "adaptive": "Q-learning NSGA-II",
    "uniform": "Uniform operator control", "random": "Random search",
}
METHOD_COLORS = {
    "nsga2": "#124e83", "adaptive": "#258469", "uniform": "#7954a0", "random": "#c66026",
}


def schedule_json(assignments):
    return {
        demand_id: dict(path=assignment.nodes, start_slot=assignment.start + 1)
        for demand_id, assignment in sorted(assignments.items())
    }


def plot_fronts(path, summary, fronts, anchors):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator

    fig, axes = plt.subplots(2, 3, figsize=(12.6, 7), layout="constrained")
    for ax, stats in zip(axes.flat, summary):
        case = stats["case"]
        for method, style, marker in (
            ("nsga2", "-", "o"), ("adaptive", "-.", "s"),
            ("uniform", "--", "v"), ("random", "--", "x"),
        ):
            points = sorted(fronts[case].get(method, {}))
            if points:
                costs, peaks = zip(*points)
                color = METHOD_COLORS[method]
                ax.step(costs, peaks, where="post", color=color, linestyle=style,
                        alpha=0.8, linewidth=1.5)
                ax.scatter(costs, peaks, color=color, marker=marker, s=22, label=METHOD_LABELS[method])
        for method, color, marker, label in (
            ("cost_first_fit", "#408747", "D", "Cost-first fit"),
            ("spectrum_ga", "#55606f", "*", "Previous spectrum GA"),
        ):
            if method in anchors[case]:
                cost, peak = anchors[case][method]
                ax.scatter(cost, peak, color=color, marker=marker, s=55, label=label, zorder=4)
        ax.set_title(case.replace("_", " "))
        ax.set_xlabel("Total routing cost")
        ax.set_ylabel("Peak spectrum slot")
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        ax.grid(alpha=0.2)
    legend = {}
    for ax in axes.flat:
        handles, labels = ax.get_legend_handles_labels()
        legend.update(dict(zip(labels, handles)))
    fig.legend(legend.values(), legend.keys(), loc="outside lower center", ncols=4)
    fig.savefig(path, dpi=170)
    plt.close(fig)


def compare_methods(path, rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.7), layout="constrained")
    cases = list(dict.fromkeys(row["case"] for row in rows))
    methods = list(dict.fromkeys(row["method"] for row in rows))
    for ax, metric, ylabel in (
        (axes[0], "hv_fraction", "Pooled-front hypervolume (%)"),
        (axes[1], "seconds", "Runtime (seconds)"),
    ):
        for index, method in enumerate(methods):
            offset = 0.23 * (index - (len(methods) - 1) / 2)
            data = [row for row in rows if row["method"] == method]
            centers = [row[f"{metric}_median"] for row in data]
            low = [center - row[f"{metric}_q1"] for center, row in zip(centers, data)]
            high = [row[f"{metric}_q3"] - center for center, row in zip(centers, data)]
            ax.errorbar(
                [index + offset for index in range(len(data))], centers, yerr=(low, high),
                fmt="o", capsize=3, color=METHOD_COLORS[method], label=METHOD_LABELS[method],
            )
        ax.set_xticks(range(len(cases)), [case.replace("_", " ") for case in cases],
                      rotation=25, ha="right")
        ax.set_ylabel(ylabel)
        ax.grid(axis="y", alpha=0.25)
    axes[0].yaxis.set_major_formatter(PercentFormatter(xmax=1))
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncols=3)
    fig.savefig(path, dpi=170)
    plt.close(fig)


def describe(values):
    center = median(values)
    q1, _, q3 = quantiles(values, n=4, method="inclusive") if len(values) > 1 else (center,) * 3
    return q1, center, q3


def run(args):
    prior = json.loads(args.prior.read_text(encoding="utf-8")) if args.prior else {}
    args.output.mkdir(parents=True, exist_ok=True)
    summaries, run_rows, front_rows, progress_rows = [], [], [], []
    method_rows, operator_rows, paired_rows = [], [], []
    methods = METHODS
    if args.adaptive:
        methods = ("nsga2", "adaptive", "random")
    elif args.operator_control:
        methods = ("adaptive", "uniform")
    fronts, anchors, exported = {}, {}, {}
    for topology, traffic in CASES:
        case = Path(traffic).stem
        links, demands = read_instance(args.data / topology, args.data / traffic)
        case_anchors = {}
        anchor_solutions = {}
        capacity_cap = None
        if case in prior:
            old = {
                int(demand_id): Assignment(tuple(record["path"]), record["start_slot"] - 1)
                for demand_id, record in prior[case]["assignments"].items()
            }
            blocked, peak = validate(links, demands, old)
            if blocked == 0:
                case_anchors["spectrum_ga"] = routing_cost(links, old), peak
                anchor_solutions["spectrum_ga"] = old
                if args.tight_capacity and peak > 0:
                    capacity_cap = peak
                    links = {
                        edge: replace(link, slices=min(link.slices, capacity_cap))
                        for edge, link in links.items()
                    }
        if args.tight_capacity and capacity_cap is None:
            raise ValueError(f"{case}: tight capacity requires a validated complete prior schedule")
        started = perf_counter()
        routes = multiobjective_routes(links, demands, args.k)
        prep_time = perf_counter() - started
        cost_bound = sum(
            min(sum(links[edge].cost for edge in route.edges) for route in pool)
            for pool in routes if pool
        )
        order = tuple(range(len(demands)))
        (blocked, peak), assignment = decode(demands, routes, order, (0,) * len(demands))
        if blocked == 0:
            cost = routing_cost(links, assignment)
            case_anchors["cost_first_fit"] = (cost, peak)
            anchor_solutions["cost_first_fit"] = assignment
        anchors[case] = case_anchors

        pooled = {}
        by_method = {method: {} for method in methods}
        fronts[case] = by_method
        records = []
        for seed in range(args.seeds):
            for offset in range(len(methods)):
                method = methods[(seed + offset) % len(methods)]
                operator_log = []
                started = perf_counter()
                front, history = search(
                    links, demands, routes, seed, population_size=args.population,
                    generations=args.generations, evolve=method != "random",
                    adaptive=method == "adaptive", uniform_operators=method == "uniform",
                    operator_log=operator_log,
                )
                seconds = perf_counter() - started
                verify_front(links, demands, front)
                records.append((method, seed, front, history, seconds))
                operator_rows.extend(
                    dict(case=case, method=method, seed=seed, **event) for event in operator_log
                )
                for point, solution in front.items():
                    archive_solution(by_method[method], point, solution)
                    archive_solution(pooled, point, solution)
        for method, point in case_anchors.items():
            verify_front(links, demands, {point: anchor_solutions[method]})
            archive_solution(pooled, point, anchor_solutions[method])
        if not pooled:
            raise RuntimeError(f"No full-admission schedule found for {case}")

        # A fixed, per-case reference shared by all runs and their checkpoints.
        known = [point for _, _, _, history, _ in records for _, points in history for point in points]
        known.extend(case_anchors.values())
        reference = tuple(max(point[axis] for point in known) + 1 for axis in (0, 1))
        pooled_hv = hypervolume(pooled, reference)
        for method, seed, front, history, seconds in records:
            hv = hypervolume(front, reference)
            run_rows.append(dict(
                case=case, method=method, seed=seed, evaluations=history[-1][0],
                points=len(front), cost_min=min((p[0] for p in front), default=""),
                peak_min=min((p[1] for p in front), default=""),
                pooled_points_hit=len(front.keys() & pooled.keys()),
                hypervolume=hv, hv_fraction=round(hv / pooled_hv, 8),
                seconds=round(seconds, 6),
            ))
            for evaluations, points in history:
                progress_rows.append(dict(
                    case=case, method=method, seed=seed, evaluations=evaluations,
                    points=len(points),
                    hv_fraction=round(hypervolume(points, reference) / pooled_hv, 8),
                ))

        case_runs = [row for row in run_rows if row["case"] == case]
        if args.operator_control:
            by_seed = {(row["seed"], row["method"]): row for row in case_runs}
            for seed in range(args.seeds):
                adaptive, uniform = (by_seed[seed, method] for method in methods)
                difference = adaptive["hypervolume"] - uniform["hypervolume"]
                paired_rows.append(dict(
                    case=case, seed=seed, hypervolume_delta=difference,
                    hv_percentage_point_delta=round(100 * difference / pooled_hv, 6),
                    adaptive_seconds=adaptive["seconds"], uniform_seconds=uniform["seconds"],
                    seconds_delta=round(adaptive["seconds"] - uniform["seconds"], 6),
                    adaptive_full_admission=int(adaptive["points"] > 0),
                    uniform_full_admission=int(uniform["points"] > 0),
                ))
        for method in methods:
            matched = [row for row in case_runs if row["method"] == method]
            statistics = {}
            for metric in ("hypervolume", "hv_fraction", "seconds"):
                for label, value in zip(("q1", "median", "q3"), describe([row[metric] for row in matched])):
                    statistics[f"{metric}_{label}"] = value
            method_rows.append(dict(
                case=case, method=method, runs=len(matched), evaluations=matched[0]["evaluations"],
                capacity_cap=capacity_cap, full_admission_runs=sum(row["points"] > 0 for row in matched),
                hv_ref_cost=reference[0], hv_ref_peak=reference[1], pooled_hypervolume=pooled_hv,
                **statistics,
            ))
        for method, method_front in {**by_method, "pooled": pooled}.items():
            for cost, peak in sorted(method_front):
                front_rows.append(dict(case=case, source=method, routing_cost=cost, peak_slot=peak))
        for method, (cost, peak) in case_anchors.items():
            front_rows.append(dict(case=case, source=method, routing_cost=cost, peak_slot=peak))
        exported[case] = {
            method: [
                dict(routing_cost=cost, peak_slot=peak, assignments=schedule_json(solution))
                for (cost, peak), solution in sorted(front.items())
            ]
            for method, front in {**by_method, "pooled": pooled}.items()
        }
        if args.operator_control:
            summaries.append(dict(
                case=case, cost_lower_bound=cost_bound, cut_peak_bound=cut_bound(links, demands),
                capacity_cap=capacity_cap,
                adaptive_points=len(by_method["adaptive"]), uniform_points=len(by_method["uniform"]),
                pooled_points=len(pooled), hv_ref_cost=reference[0], hv_ref_peak=reference[1],
                route_preparation_seconds=round(prep_time, 6),
            ))
            print(f"{case}: Q-learning {len(by_method['adaptive'])} points, "
                  f"uniform {len(by_method['uniform'])}, pooled {len(pooled)}"
                  + (f", cap {capacity_cap}" if capacity_cap is not None else ""), flush=True)
            continue
        nsga = by_method["nsga2"]
        nsga_cost, nsga_cost_peak = min(nsga, default=("", ""))
        nsga_peak_cost, nsga_peak = min(nsga, key=lambda p: (p[1], p[0]), default=("", ""))
        summary = dict(
            case=case, cost_lower_bound=cost_bound, cut_peak_bound=cut_bound(links, demands),
            nsga_points=len(nsga), random_points=len(by_method["random"]), pooled_points=len(pooled),
            nsga_min_cost=nsga_cost, peak_at_nsga_min_cost=nsga_cost_peak,
            nsga_min_peak=nsga_peak, cost_at_nsga_min_peak=nsga_peak_cost,
            hv_ref_cost=reference[0], hv_ref_peak=reference[1],
            nsga_median_hv=median(row["hv_fraction"] for row in run_rows
                                  if row["case"] == case and row["method"] == "nsga2"),
            random_median_hv=median(row["hv_fraction"] for row in run_rows
                                    if row["case"] == case and row["method"] == "random"),
            route_preparation_seconds=round(prep_time, 6),
        )
        summaries.append(summary)
        print(f"{case}: NSGA-II {len(nsga)} points, pooled {len(pooled)}; "
              f"endpoints {(nsga_cost, nsga_cost_peak)} and {(nsga_peak_cost, nsga_peak)}",
              flush=True)

    write_rows(args.output / "summary.csv", summaries)
    write_rows(args.output / "runs.csv", run_rows)
    write_rows(args.output / "fronts.csv", front_rows)
    write_rows(args.output / "convergence.csv", progress_rows)
    (args.output / "schedules.json").write_text(json.dumps(exported, indent=2) + "\n", encoding="utf-8")
    plot_fronts(args.output / "pareto.png", summaries, fronts, anchors)
    if args.adaptive or args.operator_control:
        write_rows(args.output / "comparison.csv", method_rows)
        if operator_rows:
            write_rows(args.output / "operator_choices.csv", operator_rows)
        if paired_rows:
            write_rows(args.output / "paired.csv", paired_rows)
        compare_methods(args.output / "comparison.png", method_rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--prior", type=Path, help="Optional previous single-objective schedules JSON")
    parser.add_argument("--tight-capacity", action="store_true",
                        help="Cap each link at the validated prior schedule's peak for that instance")
    parser.add_argument("--output", type=Path, help="Override the result directory for the chosen mode")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--adaptive", action="store_true", help="Include Q-learning operator selection")
    mode.add_argument("--operator-control", action="store_true",
                      help="Compare Q-learning with uniform random operator selection")
    parser.add_argument("--k", type=int, default=7, help="Routes kept per ranking (cost and length)")
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--population", type=int, default=64)
    parser.add_argument("--generations", type=int, default=40)
    args = parser.parse_args()
    if min(args.k, args.seeds) < 1 or args.population < 4 or args.generations < 0:
        parser.error("Use positive k and seeds, population of at least four, and nonnegative generations.")
    if args.tight_capacity and not args.prior:
        parser.error("--tight-capacity requires --prior with a complete schedule for every instance.")
    if args.output is None:
        name = "results_pareto"
        if args.adaptive:
            name = "results_adaptive"
        elif args.operator_control:
            name = "results_operator_control"
        if args.tight_capacity:
            name += "_tight"
        args.output = ROOT / name
    run(args)
