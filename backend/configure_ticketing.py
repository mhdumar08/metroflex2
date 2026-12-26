"""Generate a separate signing secret without printing it."""
from pathlib import Path
import secrets
from dotenv import dotenv_values, set_key

path = Path(__file__).with_name(".env")
if not path.is_file():
    raise SystemExit("backend/.env not found. Configure database and auth first.")
config = dotenv_values(path)
name = "METROFLEX_TICKET_SECRET"
existing = config.get(name)
if existing:
    if len(existing) < 43 or existing == config.get("METROFLEX_JWT_SECRET"):
        raise SystemExit("Existing ticket secret is invalid or shared with auth. Review privately.")
    print("Ticket signing secret already configured; left unchanged.")
else:
    set_key(str(path), name, secrets.token_urlsafe(48))
    print("MetroFlex ticket signing secret configured successfully.")
