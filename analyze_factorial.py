"""Paired inference for the matched operator-policy by repair experiment."""

import argparse
import csv
import json
from collections import defaultdict
from dataclasses import replace
from decimal import Decimal
from statistics import median

from analyze_operator_control import holm_adjust, paired_admission_effect, paired_effect
from benchmark import CASES, ROOT, write_rows
from benchmark_factorial import CONFIGS
from pareto_rsa import archive_solution, hypervolume, multiobjective_routes
from rsa import read_instance

CONTRASTS = (
    ("q_minus_uniform_original", (1, 0), (0, 0)),
    ("q_minus_uniform_repair", (1, 1), (0, 1)),
    ("repair_minus_original_uniform", (0, 1), (0, 0)),
    ("repair_minus_original_q", (1, 1), (1, 0)),
)


def analyze(output, expected_seeds):
    with (output / "runs.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    runs = defaultdict(dict)
    for row in rows:
        key = (int(row["seed"]), int(row["adaptive"]), int(row["repair"]))
        case = runs[row["case"]]
        if key in case or int(row["evaluations"]) != 2624:
            raise ValueError(f"Duplicate or invalid run {row['case']} {key}")
        case[key] = (set(map(tuple, json.loads(row["points"]))), Decimal(row["seconds"]))
    data = ROOT / "data_stress"
    with (data / "manifest.csv").open(newline="", encoding="utf-8") as file:
        caps = {row["case"]: int(row["capacity_cap"]) for row in csv.DictReader(file)}
    summaries, effects = [], []
    for topology, traffic in CASES:
        case = traffic.removesuffix(".csv")
        records = runs[case]
        seeds = sorted({key[0] for key in records})
        if len(seeds) != expected_seeds or set(records) != {
            (seed, int(a), int(r)) for seed in seeds for a, r in CONFIGS
        }:
            raise ValueError(f"Incomplete matched runs for {case}")
        links, demands = read_instance(data / topology, data / traffic)
        links = {edge: replace(link, slices=min(link.slices, caps[case]))
                 for edge, link in links.items()}
        routes = multiobjective_routes(links, demands, 7)
        reference = (
            1 + sum(max((sum(links[e].cost for e in route.edges) for route in pool), default=0)
                    for pool in routes),
            caps[case] + 1,
        )
        pooled = {}
        for points, _ in records.values():
            for point in points:
                archive_solution(pooled, point, None)
        denominator = hypervolume(pooled, reference)
        if denominator <= 0:
            raise ValueError(f"No valid pooled hypervolume for {case}")
        metrics = {}
        for key, (points, seconds) in records.items():
            metrics[key] = (int(bool(points)), hypervolume(points, reference), seconds)
        for adaptive, repair in CONFIGS:
            group = [metrics[s, int(adaptive), int(repair)] for s in seeds]
            summaries.append(dict(
                case=case, adaptive=int(adaptive), repair=int(repair), runs=len(group),
                full_admission_rate=sum(v[0] for v in group) / len(group),
                median_hv_fraction=median(v[1] / denominator for v in group),
                median_seconds=float(median(v[2] for v in group)),
                reference_cost=reference[0], reference_peak=reference[1], pooled_hypervolume=denominator,
            ))
        for label, left, right in CONTRASTS:
            paired = [(metrics[s, *left], metrics[s, *right]) for s in seeds]
            admission = [a[0] - b[0] for a, b in paired]
            hv = [a[1] - b[1] for a, b in paired]
            micros = [int((a[2] - b[2]) * 1_000_000) for a, b in paired]
            effects.extend((
                dict(case=case, contrast=label, metric="admission_pp", **paired_admission_effect(admission)),
                dict(case=case, contrast=label, metric="hypervolume_pp",
                     **paired_effect(hv, 100 / denominator)),
                dict(case=case, contrast=label, metric="runtime_ms", **paired_effect(micros, 0.001)),
            ))
    for row, adjusted in zip(effects, holm_adjust([row["p_exact"] for row in effects])):
        row["p_holm"] = adjusted
    write_rows(output / "summary.csv", summaries)
    write_rows(output / "paired_effects.csv", effects)
    return summaries, effects


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=type(ROOT), default=ROOT / "results_factorial_100")
    parser.add_argument("--seeds", type=int, default=100)
    args = parser.parse_args()
    _, effects = analyze(args.results, args.seeds)
    for row in effects:
        print(f"{row['case']:12} {row['contrast']:30} {row['metric']:14} "
              f"{row['effect']:9.3f} [{row['ci_low']:9.3f}, {row['ci_high']:9.3f}] "
              f"Holm={row['p_holm']:.4g}")
