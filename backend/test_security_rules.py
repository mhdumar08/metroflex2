"""Pure security rule regressions; no database or credentials required."""
import unittest
from datetime import datetime, timezone
from security_rules import fingerprint,window_start,operation,classify

class SecurityRulesTests(unittest.TestCase):
    def test_pseudonyms_are_stable_and_domain_separated(self):
        self.assertEqual(fingerprint("secret","peer","x"),fingerprint("secret","peer","x"))
        self.assertNotEqual(fingerprint("secret","peer","x"),fingerprint("secret","account","x"))
        self.assertNotEqual(fingerprint("secret","peer","x"),fingerprint("other","peer","x"))
    def test_fixed_window_floor(self):
        now=datetime(2026,1,1,0,4,59,tzinfo=timezone.utc)
        self.assertEqual(window_start(now,300),datetime(2026,1,1,tzinfo=timezone.utc))
    def test_operations_do_not_include_dynamic_path(self):
        self.assertEqual(operation("/payments/orders/private-id/confirm","POST"),"payment_write")
        self.assertEqual(operation("/gates/exit","POST"),"gate_exit")
        self.assertEqual(operation("/admin/security/events","GET"),"security_monitor")
        self.assertIsNone(operation("/docs","GET"))
    def test_validation_does_not_log_input(self):
        self.assertEqual(classify("passenger_login",422,{"secret":"password"})[-1],"INVALID_REQUEST")
    def test_known_gate_signal(self):
        self.assertEqual(classify("gate_entry",400,"INVALID_DEMO_QR"),("gate","high","denied","INVALID_DEMO_QR"))
        self.assertEqual(classify("gate_entry",409,"ENTRY_NOT_ALLOWED")[1],"warning")
        self.assertEqual(classify("gate_exit",410,"TICKET_EXPIRED")[1],"info")
    def test_unknown_detail_not_retained(self):
        self.assertEqual(classify("gate_entry",400,"secret")[-1],"GATE_SCAN_REJECTED")
        self.assertEqual(classify("payment_write",400,["secret"])[-1],"FARE_OPERATION_REJECTED")
    def test_rate_limit_is_dedicated_category(self):
        self.assertEqual(classify("passenger_login",429,limited="passenger_login"),("rate","warning","denied","RATE_LIMIT_PASSENGER_LOGIN"))
    def test_payment_review_is_not_a_success(self):
        self.assertEqual(classify("payment_write",200,review=True),("payment","high","review","PAYMENT_REVIEW_REQUIRED"))
    def test_monitor_queries_do_not_create_success_events(self):
        self.assertIsNone(classify("security_monitor",200))
    def test_role_rejection_precedes_gate_signal(self):
        self.assertEqual(classify("gate_entry",401)[0],"access")
    def test_unknown_error_only_safe_code(self):
        self.assertEqual(classify("payment_write",500,"secret")[-1],"REQUEST_FAILED")
