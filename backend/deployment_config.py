"""Explicit cloud-only validation, with optional exact-origin CORS."""
import os
from urllib.parse import urlsplit

from fastapi.middleware.cors import CORSMiddleware

SECRET_NAMES = (
    "METROFLEX_JWT_SECRET",
    "METROFLEX_TICKET_SECRET",
    "METROFLEX_ADMIN_SECRET",
    "METROFLEX_SECURITY_SECRET",
)


def validate_cloud_secrets(environ):
    if environ.get("VERCEL") != "1":
        return
    values = [environ.get(name, "") for name in SECRET_NAMES]
    missing = [name for name, value in zip(SECRET_NAMES, values) if len(value) < 43]
    if missing:
        raise RuntimeError("Missing or too-short cloud secrets: " + ", ".join(missing))
    if len(set(values)) != len(values) or environ.get("RAZORPAY_KEY_SECRET") in values:
        raise RuntimeError("Configure a different secret for each MetroFlex purpose.")


def allowed_origins(environ):
    origins = []
    cloud = environ.get("VERCEL") == "1"
    for raw in environ.get("METROFLEX_ALLOWED_ORIGINS", "").split(","):
        origin = raw.strip().rstrip("/")
        if not origin:
            continue
        parsed = urlsplit(origin)
        local_http = (not cloud and parsed.scheme == "http"
                      and parsed.hostname in {"localhost", "127.0.0.1", "::1"})
        if ((parsed.scheme != "https" and not local_http) or not parsed.hostname
                or not parsed.netloc or parsed.path or parsed.query or parsed.fragment
                or parsed.username or parsed.password or "*" in origin):
            raise RuntimeError("METROFLEX_ALLOWED_ORIGINS must contain exact HTTPS origins.")
        try:
            _ = parsed.port
        except ValueError:
            raise RuntimeError("METROFLEX_ALLOWED_ORIGINS contains an invalid port.") from None
        if origin not in origins:
            origins.append(origin)
    return origins


def configure_deployment(app):
    validate_cloud_secrets(os.environ)
    origins = allowed_origins(os.environ)
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "Accept"],
            expose_headers=["Content-Disposition", "X-Request-ID", "Retry-After"],
        )
