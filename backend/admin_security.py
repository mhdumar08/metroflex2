"""Dedicated admin tokens; no passenger token, QR token or provider key is accepted."""
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from collections import deque
from threading import Lock
from time import monotonic

import jwt
from dotenv import load_dotenv
from auth_security import hash_password, verify_password

load_dotenv(Path(__file__).with_name(".env"))
SECRET_NAME = "METROFLEX_ADMIN_SECRET"
ISSUER = "metroflex-admin"
AUDIENCE = "metroflex-operations"
ACCESS_MINUTES = 20

class AdminConfigurationError(RuntimeError):
    pass

def admin_secret():
    key = os.environ.get(SECRET_NAME, "")
    if len(key) < 43 or any(key == os.environ.get(name) for name in (
            "METROFLEX_JWT_SECRET", "METROFLEX_TICKET_SECRET", "RAZORPAY_KEY_SECRET")):
        raise AdminConfigurationError("Configure a separate admin secret using configure_admin.py")
    return key

def valid_id(value):
    return type(value) is int and 1 <= value <= 2147483647

def create_admin_token(admin_id, session_version):
    if not valid_id(admin_id) or not valid_id(session_version):
        raise ValueError("Invalid admin identity")
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub":str(admin_id), "ver":session_version,
        "iss":ISSUER,"aud":AUDIENCE,"iat":now,"exp":now+timedelta(minutes=ACCESS_MINUTES),
        "purpose":"admin-access"}, admin_secret(), algorithm="HS256")

def decode_admin_token(token):
    claims = jwt.decode(token, admin_secret(), algorithms=["HS256"],
        issuer=ISSUER, audience=AUDIENCE,
        options={"require":["sub","ver","iss","aud","iat","exp","purpose"]})
    sub, version = claims["sub"], claims["ver"]
    if (claims["purpose"] != "admin-access" or not isinstance(sub,str)
            or not sub.isascii() or not sub.isdigit() or len(sub)>10
            or not valid_id(int(sub)) or not valid_id(version)):
        raise jwt.InvalidTokenError("Invalid admin token")
    return int(sub),version

class LoginThrottle:
    """Small process-wide admission limiter for local single-worker development."""
    def __init__(self, max_attempts=12, window_seconds=60, clock=monotonic):
        self.max_attempts=max_attempts;self.window_seconds=window_seconds
        self.clock=clock;self.attempts=deque();self.lock=Lock()
    def admit(self):
        with self.lock:
            now=self.clock()
            while self.attempts and self.attempts[0]<=now-self.window_seconds:
                self.attempts.popleft()
            if len(self.attempts)>=self.max_attempts:return False
            self.attempts.append(now)
            return True
