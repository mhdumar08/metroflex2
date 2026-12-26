"""Add a random signing secret to the existing private .env, without printing it."""
from pathlib import Path
import secrets
from dotenv import dotenv_values, set_key

path = Path(__file__).with_name(".env")
key = "METROFLEX_JWT_SECRET"
if not path.is_file():
    raise SystemExit("backend/.env not found. Create the database configuration first.")
existing = dotenv_values(path).get(key)
if existing:
    if len(existing) < 43:
        raise SystemExit("Existing METROFLEX_JWT_SECRET appears too short. Review it privately.")
    print("MetroFlex JWT secret already configured; left unchanged.")
else:
    set_key(str(path), key, secrets.token_urlsafe(48))
    print("MetroFlex JWT secret configured successfully.")
