"""Line/transfer presentation derived from MetroFlex's existing route topology."""
from route_rules import CORRIDORS

def edge_lines(a, b, corridors=CORRIDORS):
    return tuple(sorted(name for name, codes in corridors.items()
                        if any((a == x and b == y) or (a == y and b == x)
                               for x, y in zip(codes, codes[1:]))))

def route_legs(codes, corridors=CORRIDORS):
    """Split the exact gate-route path into line legs, minimizing changes on that path.

    No alternative path search is performed: the gate's BFS route remains authoritative.
    """
    if len(codes) < 2:
        return []
    # Use dynamic programming for an edge shared by multiple lines. Tie-break by
    # the lexicographic line sequence so results are deterministic.
    best = {}
    for a, b in zip(codes, codes[1:]):
        choices = edge_lines(a, b, corridors)
        if not choices:
            raise ValueError("Route includes an edge outside the network")
        if not best:
            best = {line: (0, (line,)) for line in choices}
        else:
            best = {line: min((cost + int(previous != line), sequence + (line,))
                              for previous, (cost, sequence) in best.items())
                    for line in choices}
    _, lines = min(best.values())
    legs = []
    for index, line in enumerate(lines):
        if not legs or legs[-1]["line"] != line:
            legs.append({"line": line, "station_codes": [codes[index], codes[index + 1]]})
        else:
            legs[-1]["station_codes"].append(codes[index + 1])
    return legs
