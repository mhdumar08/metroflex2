"""Repeatable admin table initializer; no passenger, fare or payment rows modified."""
from database import engine
from admin_models import AdminAccount

with engine.begin() as connection:
    AdminAccount.__table__.create(connection, checkfirst=True)
print("Admin accounts table is ready. Existing project data unchanged.")
