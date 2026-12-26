"""Minimal Razorpay HTTPS client. Fixed provider, Test Mode credentials only."""
import base64
import json
import urllib.error
import urllib.request
from gateway_rules import GatewayError, test_credentials, identifier

API_ROOT = "https://api.razorpay.com/v1"
MAX_JSON_BYTES = 1024 * 1024

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def request(method, path, body=None):
    key, secret = test_credentials()
    basic = base64.b64encode((key + ":" + secret).encode()).decode("ascii")
    headers = {"Authorization": "Basic " + basic, "Accept": "application/json"}
    payload = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        payload = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(API_ROOT + path, data=payload, headers=headers, method=method)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=12) as response:
            raw = response.read(MAX_JSON_BYTES + 1)
        if len(raw) > MAX_JSON_BYTES:
            raise ValueError("oversize response")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("invalid response")
        return data
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        # Never expose provider request headers, credentials or untrusted error bodies.
        raise GatewayError(502, "RAZORPAY_TEST_API_UNAVAILABLE_OR_REJECTED") from None

def create_order(receipt, amount):
    if type(amount) is not int or amount < 100:
        raise GatewayError(400, "INVALID_TEST_ORDER_AMOUNT")
    return request("POST", "/orders", {"amount": amount, "currency": "INR", "receipt": receipt, "partial_payment": False})

def fetch_payment(payment_id):
    if not identifier(payment_id, "pay"):
        raise GatewayError(400, "INVALID_PAYMENT_ID")
    return request("GET", "/payments/" + payment_id)

def fetch_order_payments(order_id):
    if not identifier(order_id, "order"):
        raise GatewayError(400, "INVALID_ORDER_ID")
    result = request("GET", "/orders/" + order_id + "/payments")
    items = result.get("items")
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise GatewayError(502, "INVALID_PROVIDER_RESPONSE")
    # An order disallows partial payments. A truncated/ambiguous response is
    # not safe to treat as unpaid, so avoid offering another checkout.
    if type(result.get("count")) is not int or result["count"] != len(items):
        raise GatewayError(502, "INCOMPLETE_PROVIDER_PAYMENT_LIST")
    if len(items) >= 100:
        raise GatewayError(409, "TOO_MANY_PAYMENT_ATTEMPTS_REVIEW_REQUIRED")
    return items
