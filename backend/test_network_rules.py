from unittest import TestCase
from route_rules import CORRIDORS, GRAPH, planned_route
from network_rules import edge_lines, route_legs

class NetworkRulesTests(TestCase):
    def test_every_direct_edge_has_a_corridor(self):
        for a, neighbors in GRAPH.items():
            for b in neighbors:
                self.assertTrue(edge_lines(a, b))

    def test_all_station_pairs_match_existing_gate_paths(self):
        for a in GRAPH:
            for b in GRAPH:
                if a == b: continue
                with self.subTest(source=a, destination=b):
                    path = planned_route(a,b)
                    legs = route_legs(path)
                    reconstructed = legs[0]["station_codes"][:]
                    for leg in legs[1:]:
                        self.assertEqual(reconstructed[-1], leg["station_codes"][0])
                        reconstructed.extend(leg["station_codes"][1:])
                    self.assertEqual(tuple(reconstructed), path)
                    self.assertEqual(sum(len(l["station_codes"])-1 for l in legs), len(path)-1)
                    for leg in legs:
                        self.assertTrue(all(leg["line"] in edge_lines(x,y)
                                            for x,y in zip(leg["station_codes"],leg["station_codes"][1:])))

    def test_direct_blue(self):
        legs = route_legs(planned_route("MF001","MF005"))
        self.assertEqual(len(legs),1)
        self.assertEqual(legs[0]["line"],"Blue")

    def test_two_transfers(self):
        legs = route_legs(planned_route("MF001","MF051"))
        self.assertEqual([l["line"] for l in legs],["Blue","Green","Yellow"])
        self.assertEqual([l["station_codes"][-1] for l in legs],["MF004","MF030","MF051"])

    def test_reverse(self):
        legs = route_legs(planned_route("MF051","MF001"))
        self.assertEqual([l["line"] for l in legs],["Yellow","Green","Blue"])

    def test_inactive_station_is_not_in_itinerary(self):
        path = planned_route("MF001","MF005",set(GRAPH)-{"MF004"})
        self.assertEqual(path,())
        self.assertEqual(route_legs(path),[])

    def test_same_station_no_legs(self):
        self.assertEqual(route_legs(("MF001",)),[])

    def test_invalid_edge_rejected(self):
        with self.assertRaises(ValueError): route_legs(("MF001","MF051"))

    def test_shared_edges_minimum_transfers(self):
        corridors = {"A": ("a","b","c"), "B": ("a","b","c","d")}
        self.assertEqual(route_legs(("a","b","c","d"),corridors),
                         [{"line":"B","station_codes":["a","b","c","d"]}])
