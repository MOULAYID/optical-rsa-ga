import random
import unittest
from pathlib import Path

from rsa import (
    Assignment, Demand, Link, candidate_routes, decode, first_block,
    genetic_search, read_instance, validate,
)


class RoutingSpectrumTests(unittest.TestCase):
    def setUp(self):
        self.links = {(1, 2): Link(2, 4, 1), (2, 3): Link(2, 3, 1)}
        self.demands = (Demand(10, 1, 3, 2, 4), Demand(30, 3, 1, 2, 4))

    def test_reverse_routes_share_capacity(self):
        routes = candidate_routes(self.links, self.demands, 7)
        score, solution = decode(self.demands, routes, (0, 1))
        self.assertEqual(score, (1, 2))
        self.assertEqual(validate(self.links, self.demands, solution), score)
        with self.assertRaisesRegex(ValueError, "overlap"):
            validate(
                self.links, self.demands,
                {10: Assignment((1, 2, 3), 0), 30: Assignment((3, 2, 1), 0)},
            )

    def test_validator_rejects_invalid_paths_and_slots(self):
        for assignment, message in (
            (Assignment((1, 3), 0), "Missing link"),
            (Assignment((1, 2, 3), 2), "exceeded capacity"),
            (Assignment((1, 2, 3), -1), "Invalid route"),
            (Assignment((1, 2, 1, 2, 3), 0), "Invalid route"),
        ):
            with self.subTest(assignment=assignment):
                with self.assertRaisesRegex(ValueError, message):
                    validate(self.links, self.demands, {10: assignment})
        too_far = (Demand(10, 1, 3, 2, 3),)
        self.assertEqual(candidate_routes(self.links, too_far, 7), ((),))
        with self.assertRaisesRegex(ValueError, "Maximum path length"):
            validate(self.links, too_far, {10: Assignment((1, 2, 3), 0)})

    def test_first_block_matches_slotwise_scan(self):
        route = candidate_routes(self.links, self.demands, 7)[0][0]
        rng = random.Random(44)
        for _ in range(100):
            used = {edge: rng.randrange(1 << 4) for edge in route.edges}
            for width in range(1, 5):
                for limit in (None, 2, 4):
                    capacity = min(route.capacity, limit) if limit is not None else route.capacity
                    expected = next((
                        start for start in range(capacity - width + 1)
                        if all(
                            not used[edge] & (1 << slot)
                            for edge in route.edges for slot in range(start, start + width)
                        )
                    ), None)
                    self.assertEqual(first_block(route, width, used, limit), expected)

    def test_seeded_search_uses_the_same_budget_and_is_reproducible(self):
        data = Path(__file__).resolve().parent / "data"
        links, demands = read_instance(data / "Link.csv", data / "30_demands_2.csv")
        routes = candidate_routes(links, demands, 7)
        for mode in ("joint", "order_only", "route_only"):
            def search():
                return genetic_search(demands, routes, 42, population_size=8, generations=4, mode=mode)

            first = search()
            score, solution, history = first
            self.assertEqual(first, search())
            self.assertEqual(history[-1][0], 36)
            self.assertEqual(validate(links, demands, solution), score)


if __name__ == "__main__":
    unittest.main()
