from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest
from gate_rules import validate_scan, GateRejected, validate_selected_ticket

class TestGateRules(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.ticket = SimpleNamespace(version=1, source_id=1, destination_id=5,
            status="issued", entered_at=None, exited_at=None,
            expires_at=self.now + timedelta(hours=24),
            current_fare_paise=2400, paid_fare_paise=2400)

    def entered(self):
        self.ticket.status = "entered"
        self.ticket.entered_at = self.now - timedelta(minutes=20)

    def reject(self, direction, station, reason, code, version=1):
        with self.assertRaises(GateRejected) as ctx:
            validate_scan(self.ticket, direction, station, version, self.now)
        self.assertEqual((ctx.exception.reason, ctx.exception.code), (reason, code))

    def test_selected_ticket_matches(self):
        validate_selected_ticket("a", "a")
        validate_selected_ticket("a", None)  # Existing Swagger clients remain compatible.

    def test_selected_ticket_mismatch(self):
        with self.assertRaises(GateRejected) as ctx:
            validate_selected_ticket("a", "b")
        self.assertEqual((ctx.exception.reason, ctx.exception.code),
                         ("QR_DOES_NOT_MATCH_SELECTED_TICKET", 409))

    def test_valid_entry(self):
        self.assertEqual(validate_scan(self.ticket, "entry", 1, 1, self.now), "entered")

    def test_wrong_entry(self):
        self.reject("entry", 5, "INCORRECT_ENTRY_STATION", 409)

    def test_double_entry(self):
        self.entered()
        self.reject("entry", 1, "ENTRY_NOT_ALLOWED", 409)

    def test_exit_before_entry(self):
        self.reject("exit", 5, "EXIT_NOT_ALLOWED", 409)

    def test_valid_exit(self):
        self.entered()
        self.assertEqual(validate_scan(self.ticket, "exit", 5, 1, self.now), "completed")

    def test_wrong_exit(self):
        self.entered()
        self.reject("exit", 14, "EXIT_STATION_NOT_ON_BOOKED_ROUTE", 409)

    def test_completed_replay(self):
        self.entered()
        self.ticket.status = "completed"
        self.ticket.exited_at = self.now
        self.reject("exit", 5, "EXIT_NOT_ALLOWED", 409)

    def test_expired(self):
        self.ticket.expires_at = self.now
        self.reject("entry", 1, "TICKET_EXPIRED", 410)

    def test_old_version(self):
        self.ticket.version = 2
        self.reject("entry", 1, "SUPERSEDED_TICKET", 409)

    def test_unpaid_fare(self):
        self.ticket.paid_fare_paise = 2300
        self.reject("entry", 1, "INSUFFICIENT_PAID_FARE", 402)

    def test_journey_timeout(self):
        self.entered()
        self.ticket.entered_at = self.now - timedelta(minutes=121)
        self.reject("exit", 5, "JOURNEY_TIME_LIMIT_EXCEEDED", 410)

    def test_updated_destination(self):
        self.entered()
        self.ticket.version = 2
        self.ticket.destination_id = 14
        self.ticket.current_fare_paise = self.ticket.paid_fare_paise = 3200
        self.reject("exit", 14, "SUPERSEDED_TICKET", 409)
        self.reject("exit", 5, "EXIT_STATION_NOT_ON_BOOKED_ROUTE", 409, version=2)
        self.assertEqual(validate_scan(self.ticket, "exit", 14, 2, self.now), "completed")

    def test_negative_elapsed_time(self):
        self.entered()
        self.ticket.entered_at = self.now + timedelta(minutes=1)
        self.reject("exit", 5, "INVALID_JOURNEY_TIME", 409)

if __name__ == "__main__":
    unittest.main()
