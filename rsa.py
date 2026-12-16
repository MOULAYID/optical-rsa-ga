"""Static routing and spectrum assignment on a simple undirected network."""

import csv
import random
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import networkx as nx

Edge = tuple[int, int]


@dataclass(frozen=True)
class Link:
    length: int
    slices: int
    cost: int


@dataclass(frozen=True)
class Demand:
    id: int
    origin: int
    destination: int
    slots: int
    max_length: int


@dataclass(frozen=True)
class Route:
    nodes: tuple[int, ...]
    edges: tuple[Edge, ...]
    capacity: int


@dataclass(frozen=True)
class Assignment:
    nodes: tuple[int, ...]
    start: int  # Zero-based, inclusive.


def edge_key(a: int, b: int) -> Edge:
    return (min(a, b), max(a, b))


def read_rows(path: Path, fields: tuple[str, ...]) -> list[tuple[int, ...]]:
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.reader(source, delimiter=";")
        header = [cell.strip().lower() for cell in next(reader, [])]
        if any(header.count(field) != 1 for field in fields):
            raise ValueError(f"{path}: expected columns {fields}")
        indices = [header.index(field) for field in fields]
        result = []
        for row in reader:
            if any(cell.strip() for cell in row):
                try:
                    result.append(tuple(int(row[index].strip()) for index in indices))
                except (IndexError, ValueError) as error:
                    raise ValueError(f"{path}:{reader.line_num}: invalid integer row") from error
    return result


def read_instance(link_file: Path, demand_file: Path):
    links: dict[Edge, Link] = {}
    link_ids = set()
    for link_id, a, b, length, slices, cost in read_rows(
        link_file, ("index", "origin", "destination", "length", "slices", "cost")
    ):
        edge = edge_key(a, b)
        if link_id in link_ids or edge in links or a == b or length <= 0 or slices <= 0:
            raise ValueError(f"{link_file}: invalid or duplicate link {link_id}")
        link_ids.add(link_id)
        links[edge] = Link(length, slices, cost)
    if not links:
        raise ValueError(f"{link_file}: no links")
    nodes = {node for edge in links for node in edge}
    demands = tuple(Demand(*row) for row in read_rows(
        demand_file, ("index", "origin", "destination", "slots", "max_length")
    ))
    if len({demand.id for demand in demands}) != len(demands):
        raise ValueError(f"{demand_file}: duplicate demand ID")
    for demand in demands:
        if (
            {demand.origin, demand.destination} - nodes
            or demand.origin == demand.destination
            or demand.slots <= 0
            or demand.max_length <= 0
        ):
            raise ValueError(f"{demand_file}: invalid demand {demand.id}")
    return links, demands


def candidate_routes(links, demands, k: int | None, *, weight="length"):
    if weight not in {"length", "cost"}:
        raise ValueError(f"Unknown route weight: {weight}")
    if weight == "cost" and any(link.cost < 0 for link in links.values()):
        raise ValueError("Cost-ranked paths require nonnegative link costs")
    graph = nx.Graph()
    for (a, b), link in sorted(links.items()):
        graph.add_edge(a, b, length=link.length, slices=link.slices, cost=link.cost)

    cache = {}
    candidates = []
    for demand in demands:
        key = (demand.origin, demand.destination, demand.slots, demand.max_length)
        if key not in cache:
            routes = []
            eligible = nx.subgraph_view(
                graph, filter_edge=lambda a, b: graph[a][b]["slices"] >= demand.slots
            )
            try:
                paths = nx.shortest_simple_paths(
                    eligible, demand.origin, demand.destination, weight=weight
                )
                for path in paths:
                    edges = tuple(edge_key(a, b) for a, b in pairwise(path))
                    if sum(links[edge].length for edge in edges) > demand.max_length:
                        if weight == "length":
                            break
                        continue
                    routes.append(Route(tuple(path), edges, min(links[edge].slices for edge in edges)))
                    if len(routes) == k:
                        break
            except nx.NetworkXNoPath:
                pass
            cache[key] = tuple(routes)
        candidates.append(cache[key])
    return tuple(candidates)


def validate(links, demands, assignments):
    """Rebuild occupied slots with sets, independently of the bit-mask decoder."""
    by_id = {demand.id: demand for demand in demands}
    used = {edge: set() for edge in links}
    peak = 0
    for demand_id, assignment in assignments.items():
        if demand_id not in by_id:
            raise ValueError(f"Unknown demand {demand_id}")
        demand = by_id[demand_id]
        nodes = assignment.nodes
        if (
            len(nodes) < 2 or nodes[0] != demand.origin or nodes[-1] != demand.destination
            or len(set(nodes)) != len(nodes) or assignment.start < 0
        ):
            raise ValueError(f"Invalid route or slot start for demand {demand_id}")
        end = assignment.start + demand.slots
        block = set(range(assignment.start, end))
        length = 0
        for a, b in pairwise(nodes):
            edge = edge_key(a, b)
            if edge not in links or end > links[edge].slices:
                raise ValueError(f"Missing link or exceeded capacity for demand {demand_id}")
            if used[edge] & block:
                raise ValueError(f"Spectrum overlap on {edge} for demand {demand_id}")
            used[edge].update(block)
            length += links[edge].length
        if length > demand.max_length:
            raise ValueError(f"Maximum path length exceeded for demand {demand_id}")
        peak = max(peak, end)
    return len(demands) - len(assignments), peak


def first_block(route, width, used, limit=None):
    occupied = 0
    for edge in route.edges:
        occupied |= used.get(edge, 0)
    last_start = min(route.capacity, limit) - width if limit is not None else route.capacity - width
    mask = (1 << width) - 1
    start = 0
    while start <= last_start:
        conflict = occupied & (mask << start)
        if not conflict:
            return start
        # All earlier starts still cover the rightmost conflicting slot.
        start = conflict.bit_length()
    return None


def decode(demands, candidates, order, preferences=None):
    used = {}
    assignments = {}
    peak = 0
    for index in order:
        demand = demands[index]
        routes = candidates[index]
        preferred = preferences[index] if preferences is not None else None
        route = None
        start = None
        if preferred is not None and routes:
            route = routes[preferred]
            start = first_block(route, demand.slots, used)
        if start is None:
            for candidate in routes:
                limit = None if start is None else start + demand.slots - 1
                position = first_block(candidate, demand.slots, used, limit)
                if position is not None:
                    route, start = candidate, position
                    if start == 0:
                        break
        if start is not None:
            block = ((1 << demand.slots) - 1) << start
            for edge in route.edges:
                used[edge] = used.get(edge, 0) | block
            assignments[demand.id] = Assignment(route.nodes, start)
            peak = max(peak, start + demand.slots)
    return (len(demands) - len(assignments), peak), assignments


def order_crossover(first, second, rng):
    if len(first) < 2:
        return first
    left, right = sorted(rng.sample(range(len(first) + 1), 2))
    segment = first[left:right]
    inherited = set(segment)
    remaining = tuple(gene for gene in second if gene not in inherited)
    return remaining[:left] + segment + remaining[left:]


def genetic_search(
    demands, candidates, seed, *, population_size=40, generations=40, mode="joint"
):
    rng = random.Random(seed)
    input_order = tuple(range(len(demands)))
    widths_first = tuple(sorted(input_order, key=lambda i: -demands[i].slots))
    route_options = tuple(range(len(routes)) for routes in candidates)
    movable_routes = tuple(i for i, options in enumerate(route_options) if len(options) > 1)
    evolve_order = mode in {"joint", "order_only"}
    evolve_routes = mode in {"joint", "route_only"}
    default_preferences = tuple(0 for _ in demands)
    best_solution = None
    best_score = (len(demands) + 1, 0)
    evaluations = 0

    def evaluate(order, preferences):
        nonlocal best_solution, best_score, evaluations
        score, solution = decode(demands, candidates, order, preferences)
        evaluations += 1
        if score < best_score:
            best_score, best_solution = score, solution
        return score, order, preferences

    # All variants get the same k-shortest first-fit input-order starting point.
    population = [evaluate(input_order, None)]
    for index in range(1, population_size):
        order = input_order
        if evolve_order:
            order = widths_first if index == 1 else tuple(rng.sample(input_order, len(demands)))
        preferences = None
        if evolve_routes:
            preferences = default_preferences if index == 1 else tuple(
                rng.choice(options) if options else 0 for options in route_options
            )
        population.append(evaluate(order, preferences))
    history = [(evaluations, *best_score)]

    for _ in range(generations):
        next_population = [min(population, key=lambda entry: entry[0])]
        while len(next_population) < population_size:
            parents = [
                min(rng.choices(population, k=3), key=lambda entry: entry[0])
                for _ in range(2)
            ]
            _, order, preferences = parents[0]
            _, other_order, other_preferences = parents[1]
            if rng.random() < 0.9:
                if evolve_order:
                    order = order_crossover(order, other_order, rng)
                if evolve_routes and preferences is not None and other_preferences is not None:
                    preferences = tuple(
                        a if rng.random() < 0.5 else b
                        for a, b in zip(preferences, other_preferences)
                    )
            if evolve_order and len(order) > 1 and rng.random() < 0.35:
                first, second = rng.sample(range(len(order)), 2)
                modified = list(order)
                modified[first], modified[second] = modified[second], modified[first]
                order = tuple(modified)
            if evolve_routes and movable_routes and rng.random() < 0.35:
                modified = list(preferences if preferences is not None else default_preferences)
                index = rng.choice(movable_routes)
                modified[index] = rng.choice(
                    [option for option in route_options[index] if option != modified[index]]
                )
                preferences = tuple(modified)
            next_population.append(evaluate(order, preferences))
        population = next_population
        history.append((evaluations, *best_score))
    return best_score, best_solution, history
