# MetroFlex Phase 7: passenger accounts

Extract into the existing MetroFlex root. This package adds new backend files; it does not replace main.py, database.py, models.py, .env, requirements.txt or the fare components.

## Setup (PowerShell)

    cd F:\MetroFlex\backend
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements-auth.txt
    python configure_auth.py
    python init_auth_db.py
    python -m unittest test_auth_security -v

The configuration script generates a private random JWT signing secret directly in backend/.env without printing it. It preserves an existing nonempty secret. Do not share the .env file, any real passwords or JWTs. Keep the existing root .gitignore. The database initialization adds only the new users table.

Add the two lines below at the end of main.py and save:

    from auth_api import router as auth_router
    app.include_router(auth_router)

If the server was running, stop it with Ctrl+C and restart:

    python -m uvicorn main:app --reload

Open http://127.0.0.1:8000/docs.

## Swagger test sequence

1. POST /auth/register: send full_name, email and a unique test password of 12–128 characters. Example email: passenger@example.com (local demonstration only). Expected 201, profile returned without any password hash.
2. Repeat registration with the same email. Expected 409.
3. POST /auth/login: send same email and password. Expected 200 with access_token, token_type and expires_in (1800 seconds).
4. Click Authorize in Swagger, enter the access_token alone (do not add Bearer), and click Authorize. GET /auth/me should return 200 and your profile.
5. Clear authorization using the Swagger Logout button. GET /auth/me should return 401. A wrong password should also return 401.
6. Existing station/fare endpoints should remain functional.

## Test and security notes

Eleven local unit tests passed for password hashing, random salts, verification, JWT signing, issuer/audience/purpose constraints, expiry, and missing secret handling. Python source compiles. Database and HTTP tests must be performed with your actual PostgreSQL setup and installed dependencies; they were not run on this machine. This prototype stores salted scrypt hashes, not passwords. JWTs expire after 30 minutes. Keep Uvicorn on 127.0.0.1 during development. Before public deployment, implement TLS, rate limiting, verified email, password reset, token revocation/session lifecycle and deployment secret management. These accounts are MetroFlex prototype accounts, not CMRL accounts.
