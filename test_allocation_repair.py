import unittest

from allocation_repair import repair
from rsa import Assignment, Demand, Link, Route, validate


class AllocationRepairTests(unittest.TestCase):
    def test_reroutes_a_blocker_to_admit_a_demand(self):
        links = {
            (1, 2): Link(1, 1, 1),
            (1, 3): Link(1, 1, 1),
            (2, 3): Link(1, 1, 1),
        }
        demands = (Demand(1, 1, 2, 1, 3), Demand(2, 1, 2, 1, 3))
        direct = Route((1, 2), ((1, 2),), 1)
        alternate = Route((1, 3, 2), ((1, 3), (2, 3)), 1)
        score, solution = repair(demands, ((direct, alternate), (direct,)),
                                 {1: Assignment((1, 2), 0)})
        self.assertEqual(score, (0, 1))
        self.assertEqual(validate(links, demands, solution), score)
        self.assertEqual(solution[1].nodes, alternate.nodes)


if __name__ == "__main__":
    unittest.main()
