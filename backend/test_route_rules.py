from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest
from route_rules import GRAPH, planned_route, eligible_exit_codes
from gate_rules import validate_scan, GateRejected
from modification_rules import settlement

class RoutePolicyTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime.now(timezone.utc)
        self.t=SimpleNamespace(source_id=1,destination_id=5,status="entered",
            entered_at=self.now-timedelta(minutes=5),exited_at=None,
            expires_at=self.now+timedelta(hours=23),version=1,
            paid_fare_paise=2400,current_fare_paise=2400)
    def test_51_connected_stations(self):
        self.assertEqual(len(GRAPH),51)
        for s in GRAPH:
            for d in GRAPH:
                path=planned_route(s,d)
                self.assertEqual((path[0],path[-1]),(s,d))
                self.assertEqual(len(set(path)),len(path))
                self.assertTrue(all(b in GRAPH[a] for a,b in zip(path,path[1:])))
    def test_blue_forward(self):
        self.assertEqual(eligible_exit_codes("MF001","MF005"),("MF002","MF003","MF004","MF005"))
    def test_blue_reverse(self):
        self.assertEqual(eligible_exit_codes("MF005","MF001"),("MF004","MF003","MF002","MF001"))
    def test_green_interchange(self):
        self.assertEqual(planned_route("MF027","MF029"),("MF027","MF004","MF028","MF029"))
    def test_yellow_interchange(self):
        self.assertEqual(planned_route("MF051","MF031"),
                         tuple(f"MF{i:03}" for i in range(51,41,-1))+("MF030","MF031"))
    def test_closed_station(self):
        self.assertFalse(planned_route("MF051","MF030",set(GRAPH)-{"MF042"}))
    def test_unknown_station(self):
        self.assertEqual(eligible_exit_codes("MF001","UNKNOWN"),())
    def test_early_exit(self):
        self.assertEqual(validate_scan(self.t,"exit",3,1,self.now,{2,3,4,5}),"completed")
        self.assertEqual(self.t.paid_fare_paise,2400)
    def test_booked_exit(self):
        self.assertEqual(validate_scan(self.t,"exit",5,1,self.now,{2,3,4,5}),"completed")
    def test_beyond_same_fare(self):
        with self.assertRaises(GateRejected):
            validate_scan(self.t,"exit",6,1,self.now,{2,3,4,5})
    def test_off_route(self):
        with self.assertRaises(GateRejected):
            validate_scan(self.t,"exit",28,1,self.now,{2,3,4,5})
    def test_same_origin_denied(self):
        with self.assertRaises(GateRejected):
            validate_scan(self.t,"exit",1,1,self.now,{1,2,3,4,5})
    def test_after_modification(self):
        self.t.destination_id=14
        self.t.version=2
        self.t.current_fare_paise=self.t.paid_fare_paise=3200
        allowed=set(range(2,15))
        with self.assertRaises(GateRejected):
            validate_scan(self.t,"exit",14,1,self.now,allowed)
        self.assertEqual(validate_scan(self.t,"exit",5,2,self.now,allowed),"completed")
    def test_no_refunds_pre_or_post_entry(self):
        for status in ("issued","entered"):
            self.t.status=status
            q=settlement(self.t,800)
            self.assertEqual((q["simulated_refund_paise"],q["refund_review_paise"],q["paid_after_paise"]),(0,0,2400))
    def test_reupgrade_only_collect_net_difference(self):
        self.t.current_fare_paise=800
        self.assertEqual(settlement(self.t,2400)["additional_payment_paise"],0)
        self.assertEqual(settlement(self.t,3200)["additional_payment_paise"],800)
    def test_database_ids_not_sequential(self):
        mapping={"MF001":92,"MF002":81,"MF003":22,"MF004":430,"MF005":12}
        allowed=[mapping[c] for c in eligible_exit_codes("MF001","MF005")]
        self.t.source_id=92;self.t.destination_id=12
        self.assertEqual(validate_scan(self.t,"exit",430,1,self.now,allowed),"completed")
        with self.assertRaises(GateRejected):
            validate_scan(self.t,"exit",50,1,self.now,allowed)
if __name__=="__main__":
    unittest.main()
