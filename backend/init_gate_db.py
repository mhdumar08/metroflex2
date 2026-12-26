from database import engine
from gate_models import GateEvent

with engine.begin() as connection:
    GateEvent.__table__.create(bind=connection, checkfirst=True)

print("MetroFlex gate_events table is ready.")
