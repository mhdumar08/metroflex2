import os
import secrets
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4
import xml.etree.ElementTree as ET

import jwt
from ticket_security import (
    make_ticket_payload, decode_ticket_payload, expiry_from, render_demo_qr,
    ticket_secret, SECRET_NAME, PREFIX, ISSUER, AUDIENCE,
)

class TestTicketSecurity(unittest.TestCase):
    def setUp(self):
        self.secret = secrets.token_urlsafe(48)
        env = patch.dict(os.environ, {SECRET_NAME: self.secret,
                                       "METROFLEX_JWT_SECRET": secrets.token_urlsafe(48)})
        env.start()
        self.addCleanup(env.stop)
        self.id = str(uuid4())
        self.now = datetime.now(timezone.utc)
        self.expires = expiry_from(self.now)

    def token(self, version=1):
        return make_ticket_payload(self.id, version, self.now, self.expires)

    def test_valid_signature(self):
        self.assertEqual(decode_ticket_payload(self.token()), (self.id, 1))

    def test_version_binding(self):
        self.assertEqual(decode_ticket_payload(self.token(2)), (self.id, 2))
        self.assertNotEqual(self.token(1), self.token(2))

    def test_tampered_signature(self):
        prefix, sig = self.token().rsplit(".", 1)
        tampered = prefix + "." + ("A" if sig[0] != "A" else "B") + sig[1:]
        with self.assertRaises(jwt.InvalidTokenError):
            decode_ticket_payload(tampered)

    def test_wrong_signing_key(self):
        token = self.token()
        with patch.dict(os.environ, {SECRET_NAME: secrets.token_urlsafe(48)}):
            with self.assertRaises(jwt.InvalidTokenError):
                decode_ticket_payload(token)

    def test_expired(self):
        now = self.now - timedelta(days=2)
        token = make_ticket_payload(self.id, 1, now, expiry_from(now))
        with self.assertRaises(jwt.ExpiredSignatureError):
            decode_ticket_payload(token)

    def test_plain_token_rejected(self):
        with self.assertRaises(jwt.InvalidTokenError):
            decode_ticket_payload(self.token()[len(PREFIX):])

    def test_invalid_version_rejected(self):
        with self.assertRaises(ValueError):
            make_ticket_payload(self.id, 0, self.now, self.expires)

    def test_wrong_audience(self):
        token = PREFIX + jwt.encode(
            {"sub": self.id, "ver": 1, "iss": ISSUER, "aud": "other",
             "iat": self.now, "exp": self.expires, "purpose": "demo-ticket"},
            self.secret, algorithm="HS256")
        with self.assertRaises(jwt.InvalidTokenError):
            decode_ticket_payload(token)

    def test_signing_secret_separate(self):
        with patch.dict(os.environ, {"METROFLEX_JWT_SECRET": self.secret}):
            with self.assertRaises(RuntimeError):
                ticket_secret()

    def test_expiry(self):
        self.assertEqual(self.expires - self.now, timedelta(hours=24))

    def test_svg_image(self):
        svg = render_demo_qr(self.token())
        doc = ET.fromstring(svg)
        self.assertTrue(doc.tag.endswith("svg"))
        self.assertIn("DEMO ONLY", svg)
        self.assertIn("NOT A VALID CMRL TICKET", svg)

if __name__ == "__main__":
    unittest.main()
