from database import engine
from user_models import User

User.__table__.create(bind=engine, checkfirst=True)
print("MetroFlex users table is ready.")
