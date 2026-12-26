from datetime import datetime,timedelta,timezone
from types import SimpleNamespace
from unittest import TestCase
from notification_rules import expiry_notice,deadline_for,inr,provider_label,ist_time
from receipt_pdf import render_receipt

NOW=datetime(2026,12,26,10,0,tzinfo=timezone.utc)
def ticket(**kwargs):
    values=dict(id="11111111-1111-1111-1111-111111111111",status="issued",
                entered_at=None,exited_at=None,expires_at=NOW+timedelta(minutes=20))
    values.update(kwargs)
    return SimpleNamespace(**values)

class NotificationRuleTests(TestCase):
    def test_warning_threshold(self):
        self.assertEqual(expiry_notice(ticket(),NOW)["kind"],"expiry_warning")
        self.assertEqual(expiry_notice(ticket(),NOW)["occurred_at"],NOW)
        self.assertIsNone(expiry_notice(ticket(expires_at=NOW+timedelta(minutes=31)),NOW))
    def test_absolute_expiry_boundary(self):
        self.assertEqual(expiry_notice(ticket(expires_at=NOW),NOW)["kind"],"expired")
    def test_journey_limit_boundary_matches_gate(self):
        t=ticket(status="entered",entered_at=NOW-timedelta(minutes=120),expires_at=NOW+timedelta(hours=1))
        self.assertEqual(deadline_for(t),(NOW,"journey"))
        self.assertEqual(expiry_notice(t,NOW)["kind"],"expiry_warning")
        self.assertEqual(expiry_notice(t,NOW+timedelta(microseconds=1))["kind"],"expired")
    def test_absolute_earlier_than_journey(self):
        t=ticket(status="entered",entered_at=NOW-timedelta(minutes=5),expires_at=NOW+timedelta(minutes=15))
        self.assertEqual(deadline_for(t)[1],"ticket")
    def test_completed_cancelled_invalid_no_alert(self):
        for t in (ticket(status="completed"),ticket(status="cancelled"),ticket(status="entered"),ticket(status="issued",entered_at=NOW),ticket(exited_at=NOW)):
            self.assertIsNone(expiry_notice(t,NOW))
    def test_old_expired_out_of_retention(self):
        self.assertIsNone(expiry_notice(ticket(expires_at=NOW-timedelta(days=91)),NOW))
    def test_stable_key_per_stage(self):
        a=expiry_notice(ticket(),NOW)
        self.assertEqual(a["event_key"],expiry_notice(ticket(),NOW+timedelta(minutes=2))["event_key"])
        self.assertNotEqual(a["event_key"],expiry_notice(ticket(),NOW+timedelta(minutes=21))["event_key"])
    def test_exact_money_and_local_time(self):
        self.assertEqual(inr(123456),"INR 1,234.56")
        self.assertEqual(inr(0),"INR 0.00")
        self.assertEqual(inr(-800),"-INR 8.00")
        self.assertIn("03:30 PM IST",ist_time(NOW))
        self.assertEqual(provider_label("razorpay_test"),"Razorpay Test Mode")
    def test_render_receipt_and_escape_text(self):
        data=dict(id="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",ticket_id="bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
                  kind="adjustment",amount_paise=801,provider="razorpay_test",recorded_at=NOW,
                  source="Airport & <Station>",destination="Central <b>Metro</b>",previous_destination="Alandur",
                  ticket_version=2,fare_type="discounted",route_snapshot_available=True)
        result=render_receipt(data)
        self.assertTrue(result.startswith(b"%PDF-"))
        self.assertNotIn(b"/JavaScript",result)
