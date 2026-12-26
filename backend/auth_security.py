"""Password hashes and short-lived passenger access tokens for local MetroFlex."""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))
ISSUER = "metroflex"
AUDIENCE = "metroflex-passengers"
ACCESS_MINUTES = 30
SECRET_NAME = "METROFLEX_JWT_SECRET"

def secret_key():
    key = os.environ.get(SECRET_NAME, "")
    if len(key) < 43:
        raise RuntimeError("Missing or weak MetroFlex JWT secret; run python configure_auth.py")
    return key

def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=32768,
                            r=8, p=3, maxmem=64*1024*1024, dklen=32)
    return f"scrypt-v1${salt.hex()}${digest.hex()}"

def verify_password(password, stored_hash):
    try:
        scheme, salt_hex, digest_hex = stored_hash.split("$")
        if scheme != "scrypt-v1" or len(salt_hex) != 32 or len(digest_hex) != 64:
            return False
        salt, expected = bytes.fromhex(salt_hex), bytes.fromhex(digest_hex)
        actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=32768,
                                r=8, p=3, maxmem=64*1024*1024, dklen=32)
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, AttributeError):
        return False

def create_access_token(user_id):
    now = datetime.now(timezone.utc)
    return jwt.encode({
        "sub": str(user_id), "iss": ISSUER, "aud": AUDIENCE,
        "iat": now, "exp": now + timedelta(minutes=ACCESS_MINUTES),
        "purpose": "passenger-access",
    }, secret_key(), algorithm="HS256")

def decode_access_token(token):
    data = jwt.decode(token, secret_key(), algorithms=["HS256"],
                      issuer=ISSUER, audience=AUDIENCE,
                      options={"require": ["sub", "iss", "aud", "iat", "exp", "purpose"]})
    sub = data["sub"]
    if (data["purpose"] != "passenger-access" or not isinstance(sub, str)
            or not sub.isascii() or not sub.isdigit() or len(sub) > 10
            or not (1 <= int(sub) <= 2147483647)):
        raise jwt.InvalidTokenError("Invalid passenger token")
    return int(sub)
