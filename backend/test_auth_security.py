import os
import secrets
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import jwt
from auth_security import (
    hash_password, verify_password, create_access_token, decode_access_token,
    secret_key, ISSUER, AUDIENCE, SECRET_NAME,
)

class TestAuthSecurity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password = "Demo-passphrase-172!"
        cls.stored = hash_password(cls.password)

    def setUp(self):
        self.key = secrets.token_urlsafe(48)
        self.env = patch.dict(os.environ, {SECRET_NAME:self.key})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_hash_not_plaintext(self):
        self.assertNotIn(self.password, self.stored)

    def test_correct_password(self):
        self.assertTrue(verify_password(self.password, self.stored))

    def test_wrong_password(self):
        self.assertFalse(verify_password("incorrect-password", self.stored))

    def test_random_salt(self):
        self.assertNotEqual(self.stored, hash_password(self.password))

    def test_bad_hash(self):
        self.assertFalse(verify_password(self.password, "not-a-hash"))

    def test_token(self):
        self.assertEqual(decode_access_token(create_access_token(42)), 42)

    def test_bad_signature(self):
        token = create_access_token(42)
        with patch.dict(os.environ,{SECRET_NAME:secrets.token_urlsafe(48)}):
            with self.assertRaises(jwt.InvalidTokenError):
                decode_access_token(token)

    def make_claims(self):
        now = datetime.now(timezone.utc)
        return dict(sub="42", iss=ISSUER, aud=AUDIENCE, iat=now,
                    exp=now+timedelta(minutes=5), purpose="passenger-access")

    def test_expired(self):
        claims = self.make_claims()
        claims["iat"] -= timedelta(hours=2)
        claims["exp"] -= timedelta(hours=1)
        with self.assertRaises(jwt.ExpiredSignatureError):
            decode_access_token(jwt.encode(claims, self.key, algorithm="HS256"))

    def test_wrong_audience(self):
        claims = self.make_claims()
        claims["aud"] = "other"
        with self.assertRaises(jwt.InvalidTokenError):
            decode_access_token(jwt.encode(claims,self.key,algorithm="HS256"))

    def test_wrong_purpose(self):
        claims = self.make_claims()
        claims["purpose"] = "other"
        with self.assertRaises(jwt.InvalidTokenError):
            decode_access_token(jwt.encode(claims,self.key,algorithm="HS256"))

    def test_missing_secret(self):
        with patch.dict(os.environ,{SECRET_NAME:""}):
            with self.assertRaises(RuntimeError):
                secret_key()

if __name__ == "__main__":
    unittest.main()
