import random
import unittest

from benchmark_pareto import hypervolume
from pareto_rsa import (
    OPERATOR_REGIMES, OperatorLearner, archive_solution, dominates, multiobjective_routes,
    rank_and_crowding, search, verify_front,
)
from rsa import Demand, Link, candidate_routes


class ParetoRoutingTests(unittest.TestCase):
    def test_cost_order_skips_overlength_routes(self):
        links = {
            (1, 2): Link(11, 6, 1),
            (2, 4): Link(11, 6, 1),
            (1, 3): Link(3, 6, 4),
            (3, 4): Link(3, 6, 4),
            (1, 4): Link(2, 6, 12),
        }
        demands = (Demand(1, 1, 4, 2, 6),)
        cost_first = candidate_routes(links, demands, 1, weight="cost")
        self.assertEqual(cost_first[0][0].nodes, (1, 3, 4))
        combined = multiobjective_routes(links, demands, 1)
        self.assertEqual([route.nodes for route in combined[0]], [(1, 3, 4), (1, 4)])

    def test_fast_ranks_match_iterative_dominance_with_ties(self):
        rng = random.Random(7)
        for _ in range(30):
            scores = [(rng.randrange(2), rng.randrange(5), rng.randrange(5)) for _ in range(20)]
            calculated, _ = rank_and_crowding(scores)
            remaining = set(scores)
            rank = 0
            while remaining:
                front = {
                    point for point in remaining
                    if not any(other[0] < point[0] or (
                        other[0] == point[0] and dominates(other[1:], point[1:])
                    ) for other in remaining)
                }
                self.assertTrue(all(calculated[point] == rank for point in front))
                remaining -= front
                rank += 1

    def test_archive_and_hypervolume(self):
        archive = {}
        for point in ((7, 7), (6, 6), (4, 8), (9, 5), (9, 5), (6, 9)):
            archive_solution(archive, point, {})
        self.assertEqual(set(archive), {(6, 6), (4, 8), (9, 5)})
        self.assertEqual(hypervolume(archive, (11, 10)), 26)

    def test_search_finds_both_endpoints_of_a_two_demand_tradeoff(self):
        links = {
            (1, 2): Link(1, 8, 1),
            (1, 3): Link(1, 8, 2),
            (2, 3): Link(1, 8, 2),
        }
        demands = (Demand(1, 1, 2, 2, 3), Demand(2, 2, 1, 2, 3))
        routes = multiobjective_routes(links, demands, 2)
        for evolve in (False, True):
            front, history = search(
                links, demands, routes, 8, population_size=8, generations=8, evolve=evolve
            )
            self.assertEqual(set(front), {(2, 4), (5, 2)})
            self.assertEqual(history[-1][0], 72)
            verify_front(links, demands, front)

    def test_operator_learner_credit_and_terminal_update(self):
        learner = OperatorLearner(random.Random(7), epsilon=0, alpha=0.5, gamma=0.5)
        early = ("early", False)
        late = ("late", True)
        learner.update(late, 1, 4, None)
        learner.update(early, 2, 1, late)
        self.assertEqual(learner.values[early][2], 1)
        self.assertEqual(learner.choose(early), 2)
        learner.update(early, 2, 0, None)
        self.assertEqual(learner.values[early][2], 0.5)

    def test_adaptive_search_matches_initialization_and_budget(self):
        links = {
            (1, 2): Link(1, 8, 1),
            (1, 3): Link(1, 8, 2),
            (2, 3): Link(1, 8, 2),
        }
        demands = (Demand(1, 1, 2, 2, 3), Demand(2, 2, 1, 2, 3))
        routes = multiobjective_routes(links, demands, 2)
        params = dict(population_size=8, generations=8)
        log, repeated_log = [], []
        front, history = search(links, demands, routes, 8, adaptive=True, operator_log=log, **params)
        self.assertEqual(
            (front, history),
            search(links, demands, routes, 8, adaptive=True, operator_log=repeated_log, **params),
        )
        self.assertEqual(log, repeated_log)
        self.assertEqual(len(log), 8)
        self.assertEqual([entry["evaluations"] for entry in log], list(range(16, 73, 8)))
        self.assertTrue(all(entry["reward"] >= 0 for entry in log))
        self.assertTrue({entry["operator"] for entry in log} <= {op.name for op in OPERATOR_REGIMES})
        for evolve in (False, True):
            _, baseline = search(links, demands, routes, 8, evolve=evolve, **params)
            self.assertEqual(baseline[0], history[0])
            self.assertEqual(baseline[-1][0], history[-1][0])
        verify_front(links, demands, front)

    def test_uniform_control_draws_one_regime_per_generation(self):
        links = {
            (1, 2): Link(1, 8, 1),
            (1, 3): Link(1, 8, 2),
            (2, 3): Link(1, 8, 2),
        }
        demands = (Demand(1, 1, 2, 2, 3), Demand(2, 2, 1, 2, 3))
        routes = multiobjective_routes(links, demands, 2)
        params = dict(seed=11, population_size=8, generations=12)
        log = []
        front, history = search(
            links, demands, routes, uniform_operators=True, operator_log=log, **params
        )
        _, adaptive_history = search(links, demands, routes, adaptive=True, **params)
        choices = random.Random(params["seed"] ^ 0xA05)
        expected = [choices.choice(OPERATOR_REGIMES).name for _ in range(params["generations"])]
        self.assertEqual([entry["operator"] for entry in log], expected)
        self.assertEqual([entry["evaluations"] for entry in log], list(range(16, 105, 8)))
        self.assertTrue(all(entry["reward"] == "" for entry in log))
        self.assertEqual(history[0], adaptive_history[0])
        self.assertEqual(history[-1][0], adaptive_history[-1][0])
        verify_front(links, demands, front)


if __name__ == "__main__":
    unittest.main()
