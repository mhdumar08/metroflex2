from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest

from modification_rules import assert_modifiable, settlement, check_confirmation, ModificationRejected
from gate_rules import validate_scan, GateRejected

class TestModification(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.ticket = SimpleNamespace(status="entered", entered_at=self.now-timedelta(minutes=5),
            exited_at=None, expires_at=self.now+timedelta(hours=24),
            source_id=1, destination_id=5, version=1,
            current_fare_paise=2400, paid_fare_paise=2400)

    def test_active_destination_change(self):
        assert_modifiable(self.ticket, 14, self.now)

    def test_same_destination(self):
        with self.assertRaises(ModificationRejected):
            assert_modifiable(self.ticket, 5, self.now)

    def test_source_as_destination(self):
        with self.assertRaises(ModificationRejected):
            assert_modifiable(self.ticket, 1, self.now)

    def test_completed(self):
        self.ticket.status = "completed"
        with self.assertRaises(ModificationRejected):
            assert_modifiable(self.ticket, 14, self.now)

    def test_expired(self):
        self.ticket.expires_at = self.now
        with self.assertRaises(ModificationRejected):
            assert_modifiable(self.ticket, 14, self.now)

    def test_journey_timeout(self):
        self.ticket.entered_at = self.now-timedelta(minutes=121)
        with self.assertRaises(ModificationRejected):
            assert_modifiable(self.ticket, 14, self.now)

    def test_upgrade(self):
        q=settlement(self.ticket,3200)
        self.assertEqual(q["additional_payment_paise"],800)
        self.assertEqual(q["paid_after_paise"],3200)

    def test_equal_fare(self):
        q=settlement(self.ticket,2400)
        self.assertEqual(q["additional_payment_paise"],0)
        self.assertEqual(q["simulated_refund_paise"],0)

    def test_in_journey_downgrade(self):
        q=settlement(self.ticket,1600)
        self.assertEqual(q["simulated_refund_paise"],0)
        self.assertEqual(q["refund_review_paise"],0)
        self.assertEqual(q["paid_after_paise"],2400)

    def test_pre_entry_downgrade(self):
        self.ticket.status="issued"
        self.ticket.entered_at=None
        assert_modifiable(self.ticket,14,self.now)
        q=settlement(self.ticket,1600)
        self.assertEqual(q["simulated_refund_paise"],0)
        self.assertEqual(q["refund_review_paise"],0)
        self.assertEqual(q["paid_after_paise"],2400)

    def test_no_double_charge_after_downgrade(self):
        self.ticket.current_fare_paise=1600
        q=settlement(self.ticket,2400)
        self.assertEqual(q["additional_payment_paise"],0)
        self.assertEqual(q["refund_review_paise"],0)

    def test_partial_topup_uses_net_paid(self):
        self.ticket.current_fare_paise=1600
        q=settlement(self.ticket,3200)
        self.assertEqual(q["additional_payment_paise"],800)

    def test_stale_quote(self):
        with self.assertRaises(ModificationRejected):
            check_confirmation(self.ticket,settlement(self.ticket,3200),2,3200,"success")

    def test_changed_fare(self):
        with self.assertRaises(ModificationRejected):
            check_confirmation(self.ticket,settlement(self.ticket,3200),1,4000,"success")

    def test_failed_settlement(self):
        with self.assertRaises(ModificationRejected):
            check_confirmation(self.ticket,settlement(self.ticket,3200),1,3200,"failure")
        self.assertEqual((self.ticket.destination_id,self.ticket.version,self.ticket.paid_fare_paise),(5,1,2400))

    def test_new_version_and_new_destination_at_gate(self):
        q=settlement(self.ticket,3200)
        self.ticket.destination_id=14
        self.ticket.version=2
        self.ticket.current_fare_paise=q["new_fare_paise"]
        self.ticket.paid_fare_paise=q["paid_after_paise"]
        with self.assertRaises(GateRejected):
            validate_scan(self.ticket,"exit",14,1,self.now)
        with self.assertRaises(GateRejected):
            validate_scan(self.ticket,"exit",5,2,self.now)
        self.assertEqual(validate_scan(self.ticket,"exit",14,2,self.now),"completed")

if __name__ == "__main__":
    unittest.main()
