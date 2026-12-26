from database import engine
from modification_models import TicketModification

with engine.begin() as connection:
    TicketModification.__table__.create(bind=connection, checkfirst=True)
print("MetroFlex ticket_modifications table is ready.")
