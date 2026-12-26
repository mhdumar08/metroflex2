"""Test-only payment policy and validation. No live payment or refund methods."""
import hashlib
import hmac
import os
import re
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))

class GatewayError(Exception):
    def __init__(self, code, reason):
        self.code, self.reason = code, reason
        super().__init__(reason)

def payment_mode():
    value = os.getenv("METROFLEX_PAYMENT_MODE", "simulated").strip()
    if value not in ("simulated", "razorpay_test"):
        raise GatewayError(503, "INVALID_PAYMENT_MODE_LIVE_PAYMENTS_DISABLED")
    return value

def test_credentials():
    if payment_mode() != "razorpay_test":
        raise GatewayError(409, "RAZORPAY_TEST_MODE_DISABLED")
    key = os.getenv("RAZORPAY_KEY_ID", "").strip()
    secret = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
    if not re.fullmatch(r"rzp_test_[A-Za-z0-9]+", key) or not secret:
        raise GatewayError(503, "CONFIGURE_RAZORPAY_TEST_KEYS_ONLY")
    return key, secret

def require_simulated():
    if payment_mode() != "simulated":
        raise GatewayError(409, "RAZORPAY_TEST_PAYMENT_REQUIRED")

def identifier(value, prefix):
    return isinstance(value, str) and re.fullmatch(prefix + r"_[A-Za-z0-9]{1,64}", value) is not None

def signature_ok(order_id, payment_id, signature, secret):
    if not identifier(order_id, "order") or not identifier(payment_id, "pay"):
        return False
    if not isinstance(signature, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", signature):
        return False
    expected = hmac.new(secret.encode("utf-8"), (order_id + "|" + payment_id).encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.lower())

def order_fields_valid(remote, receipt, amount):
    return (
        isinstance(remote, dict) and identifier(remote.get("id"), "order")
        and remote.get("receipt") == receipt and type(remote.get("amount")) is int
        and remote["amount"] == amount and remote.get("currency") == "INR"
        and remote.get("status") == "created" and remote.get("amount_paid") == 0
        and remote.get("amount_due") == amount
    )

def captured_payment_valid(payment, order_id, amount):
    return (
        isinstance(payment, dict) and identifier(payment.get("id"), "pay")
        and payment.get("order_id") == order_id and type(payment.get("amount")) is int
        and payment["amount"] == amount and payment.get("currency") == "INR"
        and payment.get("status") == "captured" and payment.get("captured") is True
        and type(payment.get("amount_refunded")) is int and payment["amount_refunded"] == 0
    )

def dedupe_key(user_id, purpose, *parts):
    encoded = ":".join(str(v) for v in (user_id,purpose,*parts)).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
