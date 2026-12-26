"""Pure, allowlisted classification. No request bodies, URLs or exception prose."""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac

@dataclass(frozen=True)
class Rule:
    name: str
    limit: int
    seconds: int

PEER = Rule("peer_api", 300, 60)
PEER_LOGIN = Rule("peer_login", 30, 300)
REGISTER = Rule("peer_register", 10, 300)
PASSENGER_LOGIN = Rule("passenger_login", 6, 300)
ADMIN_LOGIN = Rule("admin_login", 5, 300)
PASSENGER = Rule("passenger_api", 180, 60)
ADMIN = Rule("admin_api", 120, 60)
GATE = Rule("passenger_gate", 24, 60)
PAYMENT = Rule("passenger_payment_write", 30, 60)
MAX_BODY = 32768
CATEGORIES = ("auth", "gate", "payment", "access", "rate", "admin", "validation", "system")
SEVERITIES = ("info", "warning", "high")

def fingerprint(secret, namespace, value):
    return hmac.new(secret.encode(), (namespace + "\0" + str(value)).encode(), hashlib.sha256).hexdigest()

def window_start(now, seconds):
    return datetime.fromtimestamp(int(now.timestamp()) // seconds * seconds, timezone.utc)

def operation(path, method):
    parts = path.strip("/").split("/")
    root = parts[0]
    if root == "auth":
        return {"login":"passenger_login", "register":"registration", "me":"passenger_profile"}.get(parts[-1], "auth_api")
    if root == "admin":
        if parts == ["admin","login"]: return "admin_login"
        if len(parts)>1 and parts[1]=="security": return "security_monitor"
        return "admin_read"
    if root == "gates":
        if method == "POST" and parts[-1] in ("entry","exit"): return "gate_" + parts[-1]
        return "gate_read"
    if root == "payments": return "payment_write" if method in ("POST","PUT","PATCH","DELETE") else "payment_read"
    if root == "tickets":
        if parts[-1]=="book": return "ticket_booking"
        if parts[-1]=="modify": return "ticket_modify"
        return "ticket_read" if method=="GET" else "ticket_quote"
    if root in ("notifications","receipts","network","stations","fares"): return root+"_api"
    return None

GATE_CODES = {
    "INVALID_DEMO_QR":"high", "QR_DOES_NOT_MATCH_SELECTED_TICKET":"high",
    "SUPERSEDED_TICKET":"warning", "ENTRY_NOT_ALLOWED":"warning", "EXIT_NOT_ALLOWED":"warning",
    "INSUFFICIENT_PAID_FARE":"high", "EXIT_STATION_NOT_ON_BOOKED_ROUTE":"warning",
    "INCORRECT_ENTRY_STATION":"warning", "SAME_STATION_EXIT_NOT_ALLOWED":"warning",
    "INVALID_JOURNEY_TIME":"warning", "JOURNEY_TIME_LIMIT_EXCEEDED":"info", "TICKET_EXPIRED":"info",
}
PAYMENT_CODES = {
    "INVALID_PAYMENT_SIGNATURE_OR_ORDER":"high", "PROVIDER_PAYMENT_MISMATCH":"high",
    "PROVIDER_PAYMENT_ALREADY_LINKED":"high", "PAYMENT_REFERENCE_CONFLICT":"warning",
    "PAYMENT_ORDER_CONFLICT":"warning", "FARE_CHANGED_REQUOTE":"info",
    "TICKET_VERSION_CHANGED_REQUOTE":"info", "BOOKING_REFERENCE_ALREADY_USED":"warning",
    "MODIFICATION_REFERENCE_ALREADY_USED":"warning",
}

def classify(op, status, detail=None, review=False, limited=None):
    """Return (category, severity, outcome, code), or None for ordinary reads."""
    if limited:
        return ("rate","warning","denied","RATE_LIMIT_"+limited.upper())
    if status >= 500: return ("system","warning","error","REQUEST_FAILED")
    if status in (413,422): return ("validation","warning","denied","BODY_TOO_LARGE" if status==413 else "INVALID_REQUEST")
    if op in ("passenger_login","admin_login"):
        return ("auth","info","allowed","LOGIN_ACCEPTED") if status<400 else ("auth","warning","denied","LOGIN_REJECTED")
    if status in (401,403): return ("access","warning","denied","AUTHORIZATION_REQUIRED")
    if op=="registration":
        return ("auth","info","allowed","REGISTRATION_ACCEPTED") if status<400 else ("auth","info","denied","REGISTRATION_REJECTED")
    if review: return ("payment","high","review","PAYMENT_REVIEW_REQUIRED")
    if op in ("gate_entry","gate_exit"):
        if status<400: return ("gate","info","allowed","GATE_SCAN_ACCEPTED")
        code=detail if isinstance(detail,str) and detail in GATE_CODES else ("RESOURCE_UNAVAILABLE" if status==404 else "GATE_SCAN_REJECTED")
        return ("gate",GATE_CODES.get(code,"warning"),"denied",code)
    if op in ("payment_write","ticket_booking","ticket_modify"):
        if status<400: return ("payment","info","allowed","FARE_OPERATION_ACCEPTED")
        code=detail if isinstance(detail,str) and detail in PAYMENT_CODES else ("RESOURCE_UNAVAILABLE" if status==404 else "FARE_OPERATION_REJECTED")
        return ("payment",PAYMENT_CODES.get(code,"warning"),"denied",code)
    if status==404: return ("access","info","denied","RESOURCE_UNAVAILABLE")
    if status>=400: return ("validation","info","denied","REQUEST_REJECTED")
    if op=="admin_read": return ("admin","info","allowed","ADMIN_READ")
    return None
