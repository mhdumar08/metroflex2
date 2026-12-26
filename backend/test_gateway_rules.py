import hashlib
import hmac
import os
import unittest
from unittest.mock import patch
from gateway_rules import (GatewayError,payment_mode,test_credentials,require_simulated,
                           signature_ok,order_fields_valid,captured_payment_valid,dedupe_key)
from gateway_client import create_order,fetch_payment,fetch_order_payments

class GatewayRulesTests(unittest.TestCase):
    def setUp(self):
        env=patch.dict(os.environ,{"METROFLEX_PAYMENT_MODE":"razorpay_test",
                   "RAZORPAY_KEY_ID":"rzp_test_Example01","RAZORPAY_KEY_SECRET":"test-secret"})
        env.start()
        self.addCleanup(env.stop)
        self.payment={"id":"pay_abc","order_id":"order_abc","amount":2400,
                      "currency":"INR","captured":True,"status":"captured","amount_refunded":0}

    def test_test_keys_only(self):
        self.assertEqual(test_credentials(),("rzp_test_Example01","test-secret"))
        for key in ["rzp_live_Example01","","not-a-key"]:
            with patch.dict(os.environ,{"RAZORPAY_KEY_ID":key}):
                with self.assertRaises(GatewayError):test_credentials()

    def test_missing_secret(self):
        with patch.dict(os.environ,{"RAZORPAY_KEY_SECRET":""}):
            with self.assertRaises(GatewayError):test_credentials()

    def test_invalid_mode_and_no_simulated_bypass(self):
        with self.assertRaises(GatewayError):require_simulated()
        with patch.dict(os.environ,{"METROFLEX_PAYMENT_MODE":"live"}):
            with self.assertRaises(GatewayError):payment_mode()
        with patch.dict(os.environ,{"METROFLEX_PAYMENT_MODE":"simulated"}):
            require_simulated()
            with self.assertRaises(GatewayError):test_credentials()

    def test_signature_binds_server_order_and_payment(self):
        sig=hmac.new(b"test-secret",b"order_abc|pay_abc",hashlib.sha256).hexdigest()
        self.assertTrue(signature_ok("order_abc","pay_abc",sig,"test-secret"))
        for order,payment,signature,key in [
            ("order_wrong","pay_abc",sig,"test-secret"),
            ("order_abc","pay_wrong",sig,"test-secret"),
            ("order_abc","pay_abc","0"*64,"test-secret"),
            ("order_abc","pay_abc",sig,"wrong"),
            ("order_abc","pay_abc","é"*64,"test-secret"),
        ]:self.assertFalse(signature_ok(order,payment,signature,key))

    def test_order_fields_are_server_bound(self):
        order={"id":"order_abc","receipt":"receipt1","amount":2400,
               "currency":"INR","status":"created","amount_paid":0,"amount_due":2400}
        self.assertTrue(order_fields_valid(order,"receipt1",2400))
        for key,value in [("receipt","other"),("amount",1),("currency","USD"),
                          ("status","paid"),("amount_paid",100),("amount_due",2300)]:
            self.assertFalse(order_fields_valid({**order,key:value},"receipt1",2400))

    def test_requires_exact_captured_nonrefunded_payment(self):
        self.assertTrue(captured_payment_valid(self.payment,"order_abc",2400))
        for key,value in [("order_id","order_other"),("amount",2399),("currency","USD"),
                          ("status","authorized"),("captured",False),("amount_refunded",1),
                          ("amount",True),("id","bad")]:
            self.assertFalse(captured_payment_valid({**self.payment,key:value},"order_abc",2400))

    def test_order_creation_disallows_partial_payment(self):
        with patch("gateway_client.request",return_value={"id":"order_abc"}) as request:
            create_order("receipt1",800)
            request.assert_called_once_with("POST","/orders",{"amount":800,"currency":"INR","receipt":"receipt1","partial_payment":False})
        with self.assertRaises(GatewayError):create_order("receipt1",0)

    def test_invalid_provider_ids_never_requested(self):
        with patch("gateway_client.request") as request:
            with self.assertRaises(GatewayError):fetch_payment("../orders")
            with self.assertRaises(GatewayError):fetch_order_payments("order_../bad")
            request.assert_not_called()

    def test_incomplete_payment_list_cannot_reopen_checkout(self):
        with patch("gateway_client.request",return_value={"items":[],"count":1}):
            with self.assertRaises(GatewayError):fetch_order_payments("order_abc")
        with patch("gateway_client.request",return_value={"items":[],"count":0}):
            self.assertEqual(fetch_order_payments("order_abc"),[])

    def test_deduplication_scopes_user_and_purpose(self):
        k=dedupe_key(1,"booking",1,5,"discounted")
        self.assertEqual(k,dedupe_key(1,"booking",1,5,"discounted"))
        self.assertNotEqual(k,dedupe_key(2,"booking",1,5,"discounted"))
        self.assertNotEqual(k,dedupe_key(1,"booking",1,14,"discounted"))

if __name__=="__main__":unittest.main()
