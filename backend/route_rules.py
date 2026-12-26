"""Station topology for the 51-station MetroFlex prototype.

Stable MF codes are internal, not actual database IDs or official station codes.
Select a deterministic minimum-stop itinerary using BFS (ties by code).
"""
from collections import deque

BLUE = tuple(f"MF{i:03}" for i in range(1, 27))
GREEN = ("MF027", "MF004", *(f"MF{i:03}" for i in range(28, 42)), "MF014")
YELLOW = ("MF030", *(f"MF{i:03}" for i in range(42, 52)))
CORRIDORS = {"Blue": BLUE, "Green": GREEN, "Yellow": YELLOW}
GRAPH = {}
for corridor in CORRIDORS.values():
    for code in corridor:
        GRAPH.setdefault(code, set())
    for a,b in zip(corridor, corridor[1:]):
        GRAPH[a].add(b)
        GRAPH[b].add(a)

def planned_route(source_code, destination_code, active_codes=None):
    """Return codes from origin to destination inclusive; empty if unavailable."""
    allowed = set(GRAPH) if active_codes is None else set(active_codes) & set(GRAPH)
    if source_code not in allowed or destination_code not in allowed:
        return ()
    queue = deque([(source_code,)])
    seen = {source_code}
    while queue:
        path = queue.popleft()
        last = path[-1]
        if last == destination_code:
            return path
        for neighbor in sorted(GRAPH[last]):
            if neighbor in allowed and neighbor not in seen:
                seen.add(neighbor)
                queue.append(path + (neighbor,))
    return ()

def eligible_exit_codes(source_code, destination_code, active_codes=None):
    return planned_route(source_code, destination_code, active_codes)[1:]
