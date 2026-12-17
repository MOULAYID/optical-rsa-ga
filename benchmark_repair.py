"""Pilot bounded allocation repair against the existing decoder on stress cases."""

import argparse
import csv
from dataclasses import replace
from statistics import median
from time import perf_counter

from benchmark import CASES, ROOT, write_rows
from pareto_rsa import archive_solution, hypervolume, multiobjective_routes, search, verify_front
from rsa import read_instance


def run(seeds, generations, output):
    data = ROOT / "data_stress"
    with (data / "manifest.csv").open(newline="", encoding="utf-8") as file:
        caps = {row["case"]: int(row["capacity_cap"]) for row in csv.DictReader(file)}
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    for topology, traffic in CASES:
        case = traffic.removesuffix(".csv")
        links, demands = read_instance(data / topology, data / traffic)
        links = {edge: replace(link, slices=min(link.slices, caps[case]))
                 for edge, link in links.items()}
        routes = multiobjective_routes(links, demands, 7)
        records, pooled = [], {}
        for seed in range(2000, 2000 + seeds):
            for repair in (False, True) if seed % 2 == 0 else (True, False):
                start = perf_counter()
                front, history = search(
                    links, demands, routes, seed, generations=generations,
                    uniform_operators=True, repair_blocked=repair,
                )
                seconds = perf_counter() - start
                verify_front(links, demands, front)
                for point, solution in front.items():
                    archive_solution(pooled, point, solution)
                records.append((seed, repair, front, history[-1][0], seconds))
        reference = (
            1 + sum(max((sum(links[e].cost for e in route.edges) for route in pool), default=0)
                    for pool in routes),
            caps[case] + 1,
        )
        denominator = hypervolume(pooled, reference)
        for seed, repair, front, evaluations, seconds in records:
            rows.append(dict(
                case=case, seed=seed, decoder="repair" if repair else "original",
                evaluations=evaluations, full_admission=int(bool(front)),
                hypervolume=hypervolume(front, reference) / denominator if denominator else 0,
                seconds=round(seconds, 6),
            ))
        print(case, "complete runs", *(
            sum(r["full_admission"] for r in rows if r["case"] == case and r["decoder"] == decoder)
            for decoder in ("original", "repair")
        ), flush=True)
    write_rows(output / "runs.csv", rows)
    summaries = []
    for case in dict.fromkeys(row["case"] for row in rows):
        for decoder in ("original", "repair"):
            group = [r for r in rows if r["case"] == case and r["decoder"] == decoder]
            summaries.append(dict(
                case=case, decoder=decoder, runs=len(group),
                full_admission_rate=sum(r["full_admission"] for r in group) / len(group),
                median_hypervolume=median(r["hypervolume"] for r in group),
                median_seconds=median(r["seconds"] for r in group),
            ))
    write_rows(output / "summary.csv", summaries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=3)
    parser.add_argument("--generations", type=int, default=7)
    parser.add_argument("--output", type=type(ROOT), default=ROOT / "results_repair_pilot")
    args = parser.parse_args()
    if args.seeds < 1 or args.generations < 0:
        parser.error("Use positive seeds and nonnegative generations.")
    run(args.seeds, args.generations, args.output)
