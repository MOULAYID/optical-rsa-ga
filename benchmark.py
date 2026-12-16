"""Reproduce the RSA experiments and export checked schedules and metrics."""

import argparse
import csv
import json
import random
from pathlib import Path
from time import perf_counter

from rsa import Assignment, candidate_routes, decode, genetic_search, read_instance, validate

ROOT = Path(__file__).resolve().parent
CASES = (
    ("Link.csv", "demands_1.csv"),
    *(("Link.csv", f"30_demands_{i}.csv") for i in range(1, 5)),
    ("Link1.csv", "20_demands_1.csv"),
)
GA_MODES = ("joint", "order_only", "route_only")


def cut_bound(links, demands):
    """Every crossing demand uses at least one link crossing the same cut."""
    nodes = sorted({node for edge in links for node in edge})
    bound = max((demand.slots for demand in demands), default=0)
    if len(nodes) > 16:
        return bound  # Avoid exponential preprocessing on larger graphs.
    bits = {node: 1 << i for i, node in enumerate(nodes)}
    for mask in range(1, 1 << (len(nodes) - 1)):
        crossing_links = sum(bool(mask & bits[a]) != bool(mask & bits[b]) for a, b in links)
        if crossing_links:
            width = sum(
                d.slots for d in demands
                if bool(mask & bits[d.origin]) != bool(mask & bits[d.destination])
            )
            bound = max(bound, (width + crossing_links - 1) // crossing_links)
    return bound


def exact_small(links, demands, lower_bound, upper_bound, time_limit=15):
    """Prove infeasibility below the best schedule, or find a better schedule."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import coo_array

    all_routes = candidate_routes(links, demands, k=None)
    deadline = perf_counter() + time_limit
    for peak in range(lower_bound, upper_bound):
        variables = []
        row_indices, columns = [], []
        resource_rows = {}
        for index, (demand, routes) in enumerate(zip(demands, all_routes)):
            for route in routes:
                for start in range(min(peak, route.capacity) - demand.slots + 1):
                    column = len(variables)
                    variables.append((demand.id, Assignment(route.nodes, start)))
                    row_indices.append(index)
                    columns.append(column)
                    for edge in route.edges:
                        for slot in range(start, start + demand.slots):
                            row_indices.append(resource_rows.setdefault(
                                (edge, slot), len(demands) + len(resource_rows)
                            ))
                            columns.append(column)
        if not variables:
            continue
        remaining = deadline - perf_counter()
        if remaining <= 0:
            return peak, None
        constraints = coo_array(
            (np.ones(len(columns)), (row_indices, columns)),
            shape=(len(demands) + len(resource_rows), len(variables)),
        ).tocsc()
        result = milp(
            np.zeros(len(variables)),
            integrality=np.ones(len(variables)),
            bounds=Bounds(0, 1),
            constraints=LinearConstraint(
                constraints, np.r_[np.ones(len(demands)), np.zeros(len(resource_rows))], 1
            ),
            options={"time_limit": remaining},
        )
        if result.x is not None:
            solution = dict(variable for variable, value in zip(variables, result.x) if value > 0.5)
            score = validate(links, demands, solution)
            if score == (0, peak):
                return peak, solution
        if result.status != 2:
            return peak, None
    return upper_bound, None


def random_orders(demands, routes, seed, budget, checkpoints):
    rng = random.Random(seed)
    order = tuple(range(len(demands)))
    best_score, best_solution = decode(demands, routes, order)
    history = []
    for evaluation in range(1, budget + 1):
        if evaluation > 1:
            score, solution = decode(demands, routes, rng.sample(order, len(order)))
            if score < best_score:
                best_score, best_solution = score, solution
        if evaluation in checkpoints:
            history.append((evaluation, *best_score))
    return best_score, best_solution, history


def write_rows(path, rows):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def plot_convergence(path, traces, rows, cases):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from statistics import median

    labels = {
        "joint": "Joint GA", "order_only": "Order-only GA",
        "route_only": "Route-only GA", "random_order": "Random orders",
    }
    figure, grid = plt.subplots(2, 3, figsize=(12, 6), layout="constrained")
    for ax, case in zip(grid.flat, cases):
        for method, label in labels.items():
            groups = {}
            for trace in traces:
                if trace["case"] == case and trace["method"] == method and trace["blocked"] == 0:
                    groups.setdefault(trace["evaluations"], []).append(trace["peak"])
            series = sorted(groups)
            if series:
                ax.step(series, [median(groups[x]) for x in series], label=label, where="post")
        greedy = next(row for row in rows if row["case"] == case and row["method"] == "k_shortest")
        ax.axhline(greedy["peak"], color="0.35", linestyle=":", label="k-shortest first-fit")
        ax.set_title(case.replace("_", " "))
        ax.set_xlabel("Candidate evaluations")
        ax.set_ylabel("Median peak slot")
        ax.grid(alpha=0.2)
    handles, legend = grid.flat[0].get_legend_handles_labels()
    figure.legend(handles, legend, loc="outside lower center", ncols=5)
    figure.savefig(path, dpi=160)
    plt.close(figure)


def run(args):
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    budget = args.population + args.generations * (args.population - 1)
    checkpoints = frozenset(range(args.population, budget + 1, args.population - 1))
    rows, traces, proofs = [], [], []
    schedules = {}
    case_names = []
    for topology, traffic in CASES:
        links, demands = read_instance(args.data / topology, args.data / traffic)
        case = Path(traffic).stem
        case_names.append(case)
        started = perf_counter()
        routes = candidate_routes(links, demands, args.k)
        preparation = perf_counter() - started
        best_score = (len(demands) + 1, 0)
        best_method = None
        best_seed = None
        best_solution = None

        def record(method, seed, solver):
            nonlocal best_score, best_method, best_seed, best_solution
            start = perf_counter()
            score, solution, history = solver()
            elapsed = perf_counter() - start
            if validate(links, demands, solution) != score:
                raise RuntimeError(f"Independently checked score differs for {case}/{method}")
            if score < best_score:
                best_score, best_method, best_seed, best_solution = score, method, seed, solution
            rows.append(dict(
                case=case, method=method, seed=seed, blocked=score[0], peak=score[1],
                evaluations=history[-1][0], seconds=round(elapsed, 6),
            ))
            traces.extend(dict(
                case=case, method=method, seed=seed, evaluations=evaluations,
                blocked=blocked, peak=peak,
            ) for evaluations, blocked, peak in history)

        def greedy(pool):
            score, solution = decode(demands, pool, tuple(range(len(demands))))
            return score, solution, [(1, *score)]

        record("shortest", None, lambda: greedy(tuple(options[:1] for options in routes)))
        record("k_shortest", None, lambda: greedy(routes))
        for seed in range(args.seeds):
            for mode in GA_MODES:
                record(mode, seed, lambda: genetic_search(
                    demands, routes, seed, population_size=args.population,
                    generations=args.generations, mode=mode,
                ))
            record("random_order", seed, lambda: random_orders(
                demands, routes, seed, budget, checkpoints
            ))

        lower_bound = cut_bound(links, demands)
        certified_bound = lower_bound
        if len(demands) <= 12 and best_score[0] == 0 and lower_bound < best_score[1]:
            certified_bound, exact_solution = exact_small(links, demands, lower_bound, best_score[1])
            if exact_solution is not None:
                best_score = validate(links, demands, exact_solution)
                best_method, best_seed, best_solution = "exact_milp", None, exact_solution
        optimal = best_score[0] == 0 and best_score[1] == certified_bound
        proofs.append(dict(
            case=case, topology=topology, demands=len(demands), cut_bound=lower_bound,
            certified_bound=certified_bound, best_blocked=best_score[0], best_peak=best_score[1],
            optimal=optimal, route_preparation_seconds=round(preparation, 6),
        ))
        schedules[case] = dict(
            method=best_method, seed=best_seed, blocked=best_score[0], peak=best_score[1],
            assignments={
                demand_id: dict(path=assignment.nodes, start_slot=assignment.start + 1)
                for demand_id, assignment in sorted(best_solution.items())
            },
        )
        print(f"{case}: best={best_score} ({best_method}), lower bound={certified_bound}", flush=True)

    write_rows(output / "runs.csv", rows)
    write_rows(output / "convergence.csv", traces)
    write_rows(output / "bounds.csv", proofs)
    (output / "schedules.json").write_text(json.dumps(schedules, indent=2) + "\n", encoding="utf-8")
    plot_convergence(output / "convergence.png", traces, rows, case_names)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    parser.add_argument("--k", type=int, default=7)
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--population", type=int, default=40)
    parser.add_argument("--generations", type=int, default=40)
    args = parser.parse_args()
    if min(args.k, args.seeds) < 1 or args.population < 2 or args.generations < 0:
        parser.error("Use positive k and seeds, population of at least two, and nonnegative generations.")
    run(args)
