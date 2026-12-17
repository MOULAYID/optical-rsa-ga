"""Bounded rip-up and reroute for a partially decoded RSA schedule."""

from itertools import pairwise

from rsa import Assignment, edge_key, first_block


def repair(demands, routes, assignments):
    """Try replacing up to two conflicting allocations for each blocked demand."""
    by_id = {demand.id: demand for demand in demands}
    indices = {demand.id: index for index, demand in enumerate(demands)}
    repaired = assignments.copy()

    def occupancy(schedule):
        used = {}
        for demand_id, allocation in schedule.items():
            width = by_id[demand_id].slots
            block = ((1 << width) - 1) << allocation.start
            for a, b in pairwise(allocation.nodes):
                edge = edge_key(a, b)
                used[edge] = used.get(edge, 0) | block
        return used

    for index, demand in enumerate(demands):
        if demand.id in repaired:
            continue
        owners = {}
        for other_id, other in repaired.items():
            for a, b in pairwise(other.nodes):
                edge = edge_key(a, b)
                for slot in range(other.start, other.start + by_id[other_id].slots):
                    owners[edge, slot] = other_id
        placements = []
        for route in routes[index]:
            for start in range(route.capacity - demand.slots + 1):
                blockers = {
                    owners[edge, slot] for edge in route.edges
                    for slot in range(start, start + demand.slots) if (edge, slot) in owners
                }
                if len(blockers) <= 2:
                    placements.append((len(blockers), start, route, blockers))
        placements.sort(key=lambda placement: placement[:2])
        for _, start, route, blockers in placements[:4]:
            trial = {key: value for key, value in repaired.items() if key not in blockers}
            trial[demand.id] = Assignment(route.nodes, start)
            used = occupancy(trial)
            for other_id in sorted(blockers, key=lambda key: -by_id[key].slots):
                other_index = indices[other_id]
                other_demand = by_id[other_id]
                for candidate in routes[other_index]:
                    position = first_block(candidate, other_demand.slots, used)
                    if position is None:
                        continue
                    trial[other_id] = Assignment(candidate.nodes, position)
                    block = ((1 << other_demand.slots) - 1) << position
                    for edge in candidate.edges:
                        used[edge] = used.get(edge, 0) | block
                    break
                else:
                    break
            if len(trial) == len(repaired) + 1:
                repaired = trial
                break

    peak = max((allocation.start + by_id[key].slots for key, allocation in repaired.items()), default=0)
    return (len(demands) - len(repaired), peak), repaired
