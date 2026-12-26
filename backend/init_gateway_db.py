"""Non-destructive, repeatable Phase 14 PostgreSQL schema upgrade."""
import re
from sqlalchemy import inspect, text
from database import engine
from gateway_models import GatewayOrder

if engine.dialect.name != "postgresql":
    raise SystemExit("This migration is for the existing MetroFlex PostgreSQL database.")

def simplified(expression):
    return re.sub(r"[\s()]", "", expression.lower().replace("::character varying","").replace("::text",""))

with engine.begin() as connection:
    inspector = inspect(connection)
    if not {"tickets","payments","ticket_modifications","users","stations"}.issubset(inspector.get_table_names()):
        raise RuntimeError("Install and initialize earlier MetroFlex phases first.")
    if "payment_provider" not in {c["name"] for c in inspector.get_columns("tickets")}:
        connection.execute(text("ALTER TABLE tickets ADD COLUMN payment_provider VARCHAR(20) NOT NULL DEFAULT 'simulated'"))
    checks = inspect(connection).get_check_constraints("tickets")
    if not any(c["name"] == "ck_tickets_payment_provider" for c in checks):
        connection.execute(text("ALTER TABLE tickets ADD CONSTRAINT ck_tickets_payment_provider CHECK (payment_provider IN ('simulated','razorpay_test'))"))
    payment_checks = inspect(connection).get_check_constraints("payments")
    old = [c for c in payment_checks if simplified(c["sqltext"]) == "provider='simulated'"]
    new = [c for c in payment_checks if c["name"] == "ck_payments_provider"]
    if not new and len(old) != 1:
        raise RuntimeError("Unexpected payments provider constraint; stop and inspect before changing schema.")
    for check in old:
        quoted_name = connection.dialect.identifier_preparer.quote(check["name"])
        connection.execute(text("ALTER TABLE payments DROP CONSTRAINT " + quoted_name))
    if not new:
        connection.execute(text("ALTER TABLE payments ADD CONSTRAINT ck_payments_provider CHECK (provider IN ('simulated','razorpay_test'))"))
    GatewayOrder.__table__.create(connection, checkfirst=True)
print("MetroFlex gateway schema ready. Existing tickets and payments retained.")
