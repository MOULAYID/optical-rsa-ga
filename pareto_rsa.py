"""NSGA-II for routing cost and peak occupied spectrum."""

import random
from bisect import bisect_right
from dataclasses import dataclass
from itertools import groupby, pairwise
from math import inf

from allocation_repair import repair
from rsa import candidate_routes, decode, edge_key, order_crossover, validate

Point = tuple[int, int]
Score = tuple[int, int, int]  # Blocked demands, routing cost, peak spectrum.
Genome = tuple[tuple[int, ...], tuple[int, ...] | None]


@dataclass(frozen=True)
class Operators:
    name: str
    order_mutation: float
    route_mutation: float
    reset_preference: float = 0.0


OPERATOR_REGIMES = (
    Operators("original", 0.50, 0.75),
    Operators("order_focused", 0.90, 0.10),
    Operators("route_focused", 0.20, 1.00),
    Operators("diversify", 0.85, 1.00, 0.15),
)


class OperatorLearner:
    """Online tabular Q-learning with one operator decision per generation."""

    def __init__(self, rng, *, epsilon=0.20, alpha=0.30, gamma=0.40):
        self.rng = rng
        self.epsilon = epsilon
        self.alpha = alpha
        self.gamma = gamma
        self.values = {}

    def _values(self, state):
        return self.values.setdefault(state, [0.0] * len(OPERATOR_REGIMES))

    def choose(self, state):
        values = self._values(state)
        if self.rng.random() < self.epsilon:
            return self.rng.randrange(len(values))
        best = max(values)
        return self.rng.choice([index for index, value in enumerate(values) if value == best])

    def update(self, state, action, reward, next_state):
        values = self._values(state)
        continuation = 0.0 if next_state is None else self.gamma * max(self._values(next_state))
        values[action] += self.alpha * (reward + continuation - values[action])


@dataclass(frozen=True)
class Individual:
    genome: Genome
    score: Score


def routing_cost(links, assignments):
    return sum(
        links[edge_key(a, b)].cost
        for assignment in assignments.values()
        for a, b in pairwise(assignment.nodes)
    )


def multiobjective_routes(links, demands, k):
    by_cost = candidate_routes(links, demands, k, weight="cost")
    by_length = candidate_routes(links, demands, k)
    return tuple(
        tuple(dict.fromkeys((*cheap, *short))) for cheap, short in zip(by_cost, by_length)
    )


def dominates(a: Point, b: Point):
    return a != b and a[0] <= b[0] and a[1] <= b[1]


def archive_solution(archive, point, solution):
    if point in archive or any(dominates(saved, point) for saved in archive):
        return
    for saved in list(archive):
        if dominates(point, saved):
            del archive[saved]
    archive[point] = solution


def hypervolume(points, reference):
    """Area between a nondominated minimization front and a worse reference point."""
    ref_cost, previous_peak = reference
    area = 0
    for cost, peak in sorted(points):
        area += (ref_cost - cost) * (previous_peak - peak)
        previous_peak = peak
    return area


def rank_and_crowding(scores):
    """Rank unique objective pairs in each admission class, then score crowding."""
    ranks = {}
    distances = {}
    next_rank = 0
    for _, scores_in_class in groupby(sorted(set(scores)), key=lambda entry: entry[0]):
        tails = []
        fronts = []
        # Sorted cost, then peak. A nondecreasing subsequence of peaks
        # is a dominance chain. Equal objective pairs have already been merged.
        for score in scores_in_class:
            peak = score[2]
            depth = bisect_right(tails, peak)
            ranks[score] = next_rank + depth
            if depth == len(tails):
                tails.append(peak)
                fronts.append([])
            else:
                tails[depth] = peak
            fronts[depth].append(score)
        for front in fronts:
            distances.update(dict.fromkeys(front, 0.0))
            for axis in (1, 2):
                ordered = sorted(front, key=lambda score: score[axis])
                distances[ordered[0]] = distances[ordered[-1]] = inf
                span = ordered[-1][axis] - ordered[0][axis]
                if span:
                    for left, middle, right in zip(ordered, ordered[1:], ordered[2:]):
                        distances[middle] += (right[axis] - left[axis]) / span
        next_rank += len(fronts)
    return ranks, distances


def select_survivors(individuals, population_size, rng):
    ranks, distances = rank_and_crowding(ind.score for ind in individuals)
    rng.shuffle(individuals)
    ranked = sorted(individuals, key=lambda ind: (ranks[ind.score], -distances[ind.score]))
    survivors = []
    for _, group in groupby(ranked, key=lambda ind: ranks[ind.score]):
        seen = set()
        duplicates = []
        for individual in group:
            if individual.score in seen:
                duplicates.append(individual)
            else:
                survivors.append(individual)
                seen.add(individual.score)
        survivors.extend(duplicates)
        if len(survivors) >= population_size:
            break
    return survivors[:population_size]


def search(
    links, demands, routes, seed, *, population_size=64, generations=40,
    evolve=True, adaptive=False, uniform_operators=False, operator_log=None, repair_blocked=False,
):
    if adaptive and uniform_operators:
        raise ValueError("Choose one operator selection policy")
    if (adaptive or uniform_operators) and not evolve:
        raise ValueError("Operator selection requires an evolving population")
    rng = random.Random(seed)
    order = tuple(range(len(demands)))
    widths_first = tuple(sorted(order, key=lambda index: -demands[index].slots))
    cheapest = (0,) * len(demands)
    options = tuple(tuple(range(len(pool))) for pool in routes)
    mutable_routes = tuple(index for index in order if len(options[index]) > 1)
    weights = tuple(tuple(0.65**rank for rank in pool) for pool in options)
    costs = {
        route.nodes: sum(links[edge].cost for edge in route.edges)
        for pool in routes for route in pool
    }
    archive = {}
    evaluations = 0
    if adaptive or uniform_operators:
        # A separate stream preserves the shared initial genomes and search seed.
        operator_rng = random.Random(seed ^ 0xA05)
    if adaptive:
        learner = OperatorLearner(operator_rng)
        reward_reference = (
            1 + sum(max((costs[route.nodes] for route in pool), default=0) for pool in routes),
            1 + max((link.slices for link in links.values()), default=0),
        )
        reward_scale = reward_reference[0] * reward_reference[1]

    def evaluate(genome):
        nonlocal evaluations
        (blocked, peak), assignments = decode(demands, routes, *genome)
        if repair_blocked and blocked:
            (blocked, peak), assignments = repair(demands, routes, assignments)
        cost = sum(costs[assignment.nodes] for assignment in assignments.values())
        evaluations += 1
        if blocked == 0:
            archive_solution(archive, (cost, peak), assignments)
        return Individual(genome, (blocked, cost, peak))

    def sample_genome():
        permutation = tuple(rng.sample(order, len(order)))
        # Mix slot-first routing, cheapest routing, and sparse cost-biased alternatives.
        style = rng.random()
        if style < 0.2:
            return permutation, None
        if style < 0.4:
            return permutation, cheapest
        preference = tuple(
            rng.choices(pool, weights[index])[0] if pool and rng.random() < 0.35 else 0
            for index, pool in enumerate(options)
        )
        return permutation, preference

    def breed(first, second, operators):
        permutation, preference = first.genome
        other_permutation, other_preference = second.genome
        if rng.random() < 0.9:
            permutation = order_crossover(permutation, other_permutation, rng)
            if preference is not None and other_preference is not None:
                preference = tuple(a if rng.random() < 0.5 else b
                                   for a, b in zip(preference, other_preference))
            elif rng.random() < 0.5:
                preference = other_preference
        if len(order) > 1 and rng.random() < operators.order_mutation:
            a, b = rng.sample(range(len(order)), 2)
            swapped = list(permutation)
            swapped[a], swapped[b] = swapped[b], swapped[a]
            permutation = tuple(swapped)
        if mutable_routes and rng.random() < operators.route_mutation:
            index = rng.choice(mutable_routes)
            changed = list(preference if preference is not None else cheapest)
            choices = list(options[index])
            probabilities = list(weights[index])
            probabilities[changed[index]] = 0
            changed[index] = rng.choices(choices, probabilities)[0]
            preference = tuple(changed)
        if operators.reset_preference and rng.random() < operators.reset_preference:
            preference = rng.choice((None, cheapest))
        return permutation, preference

    seeds = ((order, cheapest), (widths_first, cheapest), (order, None), (widths_first, None))
    population = [evaluate(genome) for genome in seeds[:population_size]]
    population.extend(evaluate(sample_genome()) for _ in range(population_size - len(population)))
    history = [(evaluations, tuple(sorted(archive)))]
    if adaptive:
        previous_hv = hypervolume(archive, reward_reference)
        state = ("early", False)
    operators = OPERATOR_REGIMES[0]
    for generation in range(1, generations + 1):
        if evolve:
            ranks, distances = rank_and_crowding(ind.score for ind in population)

            def parent():
                return min(rng.choices(population, k=2),
                           key=lambda ind: (ranks[ind.score], -distances[ind.score]))

            if adaptive:
                action = learner.choose(state)
                operators = OPERATOR_REGIMES[action]
            elif uniform_operators:
                operators = operator_rng.choice(OPERATOR_REGIMES)
            offspring = [
                evaluate(breed(parent(), parent(), operators)) for _ in range(population_size)
            ]
            population = select_survivors(population + offspring, population_size, rng)
            if adaptive:
                current_hv = hypervolume(archive, reward_reference)
                gain = current_hv - previous_hv
                reward = gain / reward_scale
                next_state = ("early" if 2 * generation < generations else "late", gain > 0)
                learner.update(state, action, reward, next_state if generation < generations else None)
                if operator_log is not None:
                    operator_log.append(dict(
                        generation=generation, evaluations=evaluations, phase=state[0],
                        previous_improved=state[1], operator=operators.name,
                        hypervolume_gain=gain, reward=reward,
                    ))
                previous_hv, state = current_hv, next_state
            elif uniform_operators and operator_log is not None:
                operator_log.append(dict(
                    generation=generation, evaluations=evaluations, phase="",
                    previous_improved="", operator=operators.name, hypervolume_gain="", reward="",
                ))
        else:
            for _ in range(population_size):
                evaluate(sample_genome())
        history.append((evaluations, tuple(sorted(archive))))
    return archive, history


def verify_front(links, demands, front):
    for (cost, peak), assignments in front.items():
        if any(dominates(other, (cost, peak)) for other in front):
            raise ValueError(f"Dominated Pareto point {(cost, peak)}")
        if validate(links, demands, assignments) != (0, peak):
            raise ValueError(f"Invalid allocation for Pareto point {(cost, peak)}")
        if routing_cost(links, assignments) != cost:
            raise ValueError(f"Routing cost mismatch for Pareto point {(cost, peak)}")
