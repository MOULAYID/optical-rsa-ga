"""Construct and calibrate certified RSA stress demands using held-out pilot seeds."""

import argparse
import csv
import json
import random
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from shutil import copyfile

import networkx as nx

from benchmark import CASES, ROOT, write_rows
from benchmark_pareto import schedule_json
from pareto_rsa import multiobjective_routes, search, verify_front
from rsa import Assignment, Demand, Route, edge_key, first_block, read_instance, validate

LOAD_FRACTIONS = (0.20, 0.40, 0.60, 0.80, 1.00)
PILOT_SEEDS = range(1000, 1005)


def load_witness(record):
    return {
        int(demand_id): Assignment(tuple(allocation["path"]), allocation["start_slot"] - 1)
        for demand_id, allocation in record["assignments"].items()
    }


def add_demands(links, demands, witness, seed):
    """Fill unused spectrum with additional demands and retain their allocations."""
    rng = random.Random(seed)
    graph = nx.Graph(sorted(links))
    paths = []
    for source in sorted(graph):
        for target in sorted(node for node in graph if node > source):
            for path in nx.all_simple_paths(graph, source, target, cutoff=3):
                edges = tuple(edge_key(a, b) for a, b in pairwise(path))
                paths.append(Route(tuple(path), edges, min(links[edge].slices for edge in edges)))

    occupied = dict.fromkeys(links, 0)
    for demand in demands:
        allocation = witness[demand.id]
        block = ((1 << demand.slots) - 1) << allocation.start
        for a, b in pairwise(allocation.nodes):
            occupied[edge_key(a, b)] |= block
    initial_load = sum(mask.bit_count() for mask in occupied.values())
    added = []
    next_id = max(demand.id for demand in demands) + 1
    while True:
        placements = [
            (route, width)
            for route in paths for width in range(1, 5)
            if first_block(route, width, occupied) is not None
        ]
        if not placements:
            break
        rng.shuffle(placements)
        placements.sort(key=lambda item: len(item[0].edges) * item[1], reverse=True)
        route, width = rng.choice(placements[:10])
        block = (1 << width) - 1
        starts = [
            start for start in range(route.capacity - width + 1)
            if all(not occupied[edge] & (block << start) for edge in route.edges)
        ]
        start = rng.choice(starts)
        for edge in route.edges:
            occupied[edge] |= block << start
        path = route.nodes if rng.random() < 0.5 else route.nodes[::-1]
        length = sum(links[edge].length for edge in route.edges)
        demand = Demand(next_id, path[0], path[-1], width, length + length // 5)
        added.append((demand, Assignment(path, start)))
        next_id += 1
    return initial_load, added


def calibrate(links, demands, witness, additions):
    cumulative = [0]
    for demand, allocation in additions:
        cumulative.append(cumulative[-1] + demand.slots * (len(allocation.nodes) - 1))
    if not additions:
        raise ValueError("No unused spectrum was available to construct a harder case")
    prefixes = {}
    for fraction in LOAD_FRACTIONS:
        count = next(i for i, load in enumerate(cumulative) if load >= fraction * cumulative[-1])
        prefixes.setdefault(count, fraction)

    profiles = []
    for count, fraction in prefixes.items():
        extra = additions[:count]
        traffic = (*demands, *(demand for demand, _ in extra))
        routes = multiobjective_routes(links, traffic, 7)
        certificate = {**witness, **{demand.id: allocation for demand, allocation in extra}}
        certificate_in_pool = all(
            any(route.nodes == certificate[demand.id].nodes for route in pool)
            for demand, pool in zip(traffic, routes)
        )
        successes = []
        for seed in PILOT_SEEDS:
            front, _ = search(links, traffic, routes, seed)
            verify_front(links, traffic, front)
            successes.append(int(bool(front)))
        profiles.append(dict(
            target_fraction=fraction, added_demands=count, added_link_slots=cumulative[count],
            pilot_admission=sum(successes), certificate_in_pool=certificate_in_pool, **{
                f"seed_{seed}": outcome for seed, outcome in zip(PILOT_SEEDS, successes)
            },
        ))
    eligible = [row for row in profiles if row["certificate_in_pool"] or row["pilot_admission"]]
    if not eligible:
        raise ValueError("No stress profile has certified feasibility in the candidate-route pool")
    selected = min(eligible, key=lambda row: (
        abs(2 * row["pilot_admission"] - len(PILOT_SEEDS)), -row["added_link_slots"],
    ))
    return selected, profiles


def run(output):
    source = ROOT / "data"
    prior = json.loads((ROOT / "results/schedules.json").read_text(encoding="utf-8"))
    output.mkdir(parents=True, exist_ok=True)
    witnesses, pilot_rows, manifests = {}, [], []
    for index, (topology, traffic_file) in enumerate(CASES):
        case = Path(traffic_file).stem
        links, demands = read_instance(source / topology, source / traffic_file)
        witness = load_witness(prior[case])
        blocked, cap = validate(links, demands, witness)
        if blocked:
            raise ValueError(f"{case}: cannot construct stress traffic from a partial witness")
        capped = {edge: replace(link, slices=min(link.slices, cap)) for edge, link in links.items()}
        initial_load, additions = add_demands(capped, demands, witness, 6201 + index)
        selected, profiles = calibrate(capped, demands, witness, additions)
        pilot_rows.extend(dict(case=case, selected=row is selected, **row) for row in profiles)
        selected_extra = additions[:selected["added_demands"]]
        traffic = (*demands, *(demand for demand, _ in selected_extra))
        witness.update((demand.id, assignment) for demand, assignment in selected_extra)
        if validate(capped, traffic, witness) != (0, cap):
            raise ValueError(f"{case}: invalid generated witness")
        copyfile(source / topology, output / topology)
        with (output / traffic_file).open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, delimiter=";")
            writer.writerow(("index", "origin", "destination", "slots", "max_length"))
            writer.writerows((d.id, d.origin, d.destination, d.slots, d.max_length) for d in traffic)
        witnesses[case] = dict(blocked=0, peak=cap, assignments=schedule_json(witness))
        manifests.append(dict(
            case=case, topology=topology, capacity_cap=cap, base_demands=len(demands),
            stress_demands=len(traffic), witness_link_slots=initial_load + selected["added_link_slots"],
            link_slots=sum(link.slices for link in capped.values()), **selected,
        ))
        print(f"{case}: {len(demands)} to {len(traffic)} demands, "
              f"pilot {selected['pilot_admission']}/{len(PILOT_SEEDS)}, cap {cap}", flush=True)
    (output / "witnesses.json").write_text(json.dumps(witnesses, indent=2) + "\n", encoding="utf-8")
    write_rows(output / "manifest.csv", manifests)
    write_rows(output / "pilot.csv", pilot_rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data_stress")
    run(parser.parse_args().output)
