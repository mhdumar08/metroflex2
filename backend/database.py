"""PostgreSQL connection settings for local development and Vercel."""
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import NullPool

load_dotenv(Path(__file__).with_name(".env"))


def database_settings(environ):
    """Resolve deployment settings without connecting or exposing credentials."""
    raw = environ.get("DATABASE_URL", "").strip()
    cloud = environ.get("VERCEL") == "1"
    if raw:
        try:
            url = make_url(raw)
        except Exception:
            raise RuntimeError("DATABASE_URL is invalid; check the PostgreSQL connection string.") from None
        if url.drivername not in {"postgres", "postgresql", "postgresql+psycopg"}:
            raise RuntimeError("DATABASE_URL must be a PostgreSQL URI.")
        if not url.host or not url.database:
            raise RuntimeError("DATABASE_URL must specify the database host and name.")
        url = url.set(drivername="postgresql+psycopg")
        if cloud or url.host.endswith(".neon.tech"):
            sslmode = url.query.get("sslmode", "require")
            if sslmode not in {"require", "verify-ca", "verify-full"}:
                raise RuntimeError("Cloud PostgreSQL requires sslmode=require or stronger.")
            url = url.update_query_dict({"sslmode": sslmode})
        # Use Neon's PgBouncer pooling, not one persistent pool per serverless
        # worker. Disable psycopg automatic prepared statements for transaction
        # pooling compatibility.
        options = {
            "poolclass": NullPool,
            "connect_args": {"prepare_threshold": None, "connect_timeout": 10},
            "hide_parameters": True,
        }
        return url, options

    if cloud:
        raise RuntimeError("DATABASE_URL must be configured in Vercel environment variables.")

    # Backward-compatible local PostgreSQL configuration.
    url = URL.create(
        drivername="postgresql+psycopg",
        username=environ.get("DB_USER"),
        password=environ.get("DB_PASSWORD"),
        host=environ.get("DB_HOST"),
        port=int(environ.get("DB_PORT", "5432")),
        database=environ.get("DB_NAME"),
    )
    return url, {"pool_pre_ping": True, "hide_parameters": True}


DATABASE_URL, ENGINE_OPTIONS = database_settings(os.environ)
engine = create_engine(DATABASE_URL, **ENGINE_OPTIONS)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
