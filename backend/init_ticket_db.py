from database import engine
from ticket_models import Ticket, Payment

with engine.begin() as connection:
    Ticket.__table__.create(bind=connection, checkfirst=True)
    Payment.__table__.create(bind=connection, checkfirst=True)

print("MetroFlex tickets and payments tables are ready.")
