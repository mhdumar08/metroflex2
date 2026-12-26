"""Repeatable initializer for Phase 17. No existing ticket/payment rows changed."""
from database import engine
from notification_models import PassengerNotification

with engine.begin() as connection:
    PassengerNotification.__table__.create(connection,checkfirst=True)
print("Passenger notifications table is ready. Existing project data unchanged.")
