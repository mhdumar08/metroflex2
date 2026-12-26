"""Offline Vercel configuration and backward compatibility checks."""
import os
import secrets
import subprocess
import sys
import unittest

from sqlalchemy.pool import NullPool

from database import database_settings
from deployment_config import SECRET_NAMES, allowed_origins, validate_cloud_secrets


class DeploymentConfigTest(unittest.TestCase):
    def test_local_db_settings(self):
        url, opts = database_settings({"DB_USER": "test", "DB_PASSWORD": "test-local",
                                       "DB_HOST": "localhost", "DB_PORT": "5433", "DB_NAME": "metroflex"})
        self.assertEqual(url.database, "metroflex")
        self.assertEqual(url.port, 5433)
        self.assertEqual(url.drivername, "postgresql+psycopg")
        self.assertTrue(opts["pool_pre_ping"])

    def test_neon_url_and_pooling(self):
        url, opts = database_settings({"VERCEL": "1", "DATABASE_URL":
            "postgres://demo:dummy%40password@example-pooler.neon.tech/neondb?sslmode=require&channel_binding=require"})
        self.assertEqual(url.drivername, "postgresql+psycopg")
        self.assertEqual(url.password, "dummy@password")
        self.assertEqual(url.query["channel_binding"], "require")
        self.assertEqual(url.query["sslmode"], "require")
        self.assertIs(opts["poolclass"], NullPool)
        self.assertIsNone(opts["connect_args"]["prepare_threshold"])

    def test_cloud_requires_url(self):
        with self.assertRaisesRegex(RuntimeError, "DATABASE_URL"):
            database_settings({"VERCEL": "1"})

    def test_neon_requires_ssl(self):
        with self.assertRaisesRegex(RuntimeError, "sslmode"):
            database_settings({"VERCEL": "1", "DATABASE_URL":
                "postgresql://demo:dummy@example.neon.tech/neondb?sslmode=disable"})

    def test_default_tls(self):
        url, _ = database_settings({"DATABASE_URL": "postgresql://demo:dummy@example.neon.tech/neondb"})
        self.assertEqual(url.query["sslmode"], "require")

    def test_invalid_nonpostgres(self):
        with self.assertRaises(RuntimeError):
            database_settings({"DATABASE_URL": "sqlite:///file.db"})

    def test_secrets_checked_on_vercel(self):
        validate_cloud_secrets({})
        with self.assertRaisesRegex(RuntimeError, "METROFLEX_JWT_SECRET"):
            validate_cloud_secrets({"VERCEL":"1"})
        env = {"VERCEL":"1", **{name:secrets.token_urlsafe(48) for name in SECRET_NAMES}}
        validate_cloud_secrets(env)
        env[SECRET_NAMES[1]] = env[SECRET_NAMES[0]]
        with self.assertRaisesRegex(RuntimeError, "different secret"):
            validate_cloud_secrets(env)

    def test_cors_opt_in(self):
        self.assertEqual(allowed_origins({}), [])
        self.assertEqual(allowed_origins({"METROFLEX_ALLOWED_ORIGINS":
            "https://demo.example, https://demo.example/,http://localhost:5173"}),
            ["https://demo.example", "http://localhost:5173"])
        for invalid in ["*", "https://*.example", "https://example.com/path", "http://example.com",
                        "https://user@example.com", "https://example.com?query=1"]:
            with self.assertRaises(RuntimeError):
                allowed_origins({"METROFLEX_ALLOWED_ORIGINS": invalid})
        with self.assertRaises(RuntimeError):
            allowed_origins({"VERCEL":"1", "METROFLEX_ALLOWED_ORIGINS":"http://localhost:5173"})

    def test_asgi_import_in_cloud(self):
        env = {**os.environ, "VERCEL":"1",
               "DATABASE_URL":"postgresql://dummy:dummy@example-pooler.neon.tech/neondb?sslmode=require",
               "METROFLEX_ALLOWED_ORIGINS":"https://demo.example",
               "METROFLEX_PAYMENT_MODE":"simulated",
               **{name:secrets.token_urlsafe(48) for name in SECRET_NAMES}}
        code = """
from fastapi.testclient import TestClient
from main import app
client = TestClient(app)
assert client.get('/health').json() == {'status': 'healthy'}
assert client.get('/').json()['project'] == 'MetroFlex'
assert '/auth/login' in client.get('/openapi.json').json()['paths']
allowed = client.options('/auth/login', headers={'Origin':'https://demo.example',
    'Access-Control-Request-Method':'POST','Access-Control-Request-Headers':'Content-Type'})
assert allowed.status_code == 200
assert allowed.headers['access-control-allow-origin'] == 'https://demo.example'
denied = client.options('/auth/login', headers={'Origin':'https://other.example',
    'Access-Control-Request-Method':'POST'})
assert denied.status_code == 400
"""
        result = subprocess.run([sys.executable, "-c", code], env=env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

if __name__ == "__main__":
    unittest.main()
