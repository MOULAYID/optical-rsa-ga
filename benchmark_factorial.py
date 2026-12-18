"""Matched Q-learning/uniform and repair/no-repair experiment."""

import argparse
import csv
import json
from dataclasses import replace
from time import perf_counter

from benchmark import CASES, ROOT
from pareto_rsa import multiobjective_routes, search, verify_front
from rsa import read_instance

CONFIGS = ((False, False), (True, False), (False, True), (True, True))
FIELDS = ("case", "seed", "adaptive", "repair", "evaluations", "seconds", "points")


def run(output, seeds=100, start_seed=2000):
    output.mkdir(parents=True, exist_ok=True)
    path = output / "runs.csv"
    completed = set()
    if path.exists():
        with path.open(newline="", encoding="utf-8") as file:
            for row in csv.DictReader(file):
                completed.add((row["case"], int(row["seed"]), int(row["adaptive"]), int(row["repair"])))
    data = ROOT / "data_stress"
    with (data / "manifest.csv").open(newline="", encoding="utf-8") as file:
        caps = {row["case"]: int(row["capacity_cap"]) for row in csv.DictReader(file)}
    for topology, traffic in CASES:
        case = traffic.removesuffix(".csv")
        links, demands = read_instance(data / topology, data / traffic)
        links = {edge: replace(link, slices=min(link.slices, caps[case]))
                 for edge, link in links.items()}
        routes = multiobjective_routes(links, demands, 7)
        for seed in range(start_seed, start_seed + seeds):
            # Rotate and reverse order across seeds to reduce timing-order bias.
            order = CONFIGS[seed % 4:] + CONFIGS[:seed % 4]
            if (seed // 4) % 2:
                order = tuple(reversed(order))
            for adaptive, repair in order:
                key = (case, seed, int(adaptive), int(repair))
                if key in completed:
                    continue
                start = perf_counter()
                front, history = search(
                    links, demands, routes, seed, generations=40, population_size=64,
                    adaptive=adaptive, uniform_operators=not adaptive, repair_blocked=repair,
                )
                seconds = perf_counter() - start
                verify_front(links, demands, front)
                if history[-1][0] != 2624:
                    raise ValueError("Unexpected evaluation count")
                row = dict(zip(FIELDS, (*key, history[-1][0], round(seconds, 6),
                                        json.dumps(sorted(front)))))
                with path.open("a", newline="", encoding="utf-8") as file:
                    writer = csv.DictWriter(file, fieldnames=FIELDS)
                    if file.tell() == 0:
                        writer.writeheader()
                    writer.writerow(row)
                completed.add(key)
            if (seed - start_seed + 1) % 10 == 0:
                print(f"{case}: {seed - start_seed + 1}/{seeds} matched seeds", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=type(ROOT), default=ROOT / "results_factorial_100")
    parser.add_argument("--seeds", type=int, default=100)
    parser.add_argument("--start-seed", type=int, default=2000)
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("--seeds must be positive")
    run(args.output, args.seeds, args.start_seed)
