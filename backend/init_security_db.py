"""Repeatable PostgreSQL migration. Never alters historical fares or deletes events."""
import os
import secrets
from pathlib import Path
from dotenv import load_dotenv,set_key
from sqlalchemy import text
from database import engine
from security_models import SecurityRateBucket,SecurityEvent
from security_service import security_secret,SECRET_NAME

env_file=Path(__file__).with_name(".env")
load_dotenv(env_file)
if not os.environ.get(SECRET_NAME):
    if not env_file.is_file():
        raise SystemExit("Existing backend .env missing. Complete previous configurations first.")
    value=secrets.token_urlsafe(48)
    set_key(str(env_file),SECRET_NAME,value)
    os.environ[SECRET_NAME]=value
security_secret()
if engine.dialect.name!="postgresql":
    raise SystemExit("Phase 18 requires PostgreSQL.")
with engine.begin() as conn:
    # Index creation checks existing data atomically; do not silently discard duplicates.
    duplicate=conn.execute(text("SELECT 1 FROM gate_events WHERE decision='accepted' GROUP BY ticket_id,direction HAVING count(*)>1 LIMIT 1")).first()
    if duplicate:
        raise SystemExit("Duplicate accepted gate events found. Back up and investigate historical records before migration.")
    SecurityRateBucket.__table__.create(conn,checkfirst=True)
    SecurityEvent.__table__.create(conn,checkfirst=True)
    conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_gate_one_accepted_direction ON gate_events (ticket_id,direction) WHERE decision='accepted'"))
print("Phase 18 security tables and gate uniqueness protection ready. Existing journey and payment data unchanged.")
