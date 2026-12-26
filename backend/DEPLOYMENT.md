# MetroFlex API — Vercel deployment

This is a demonstration system, not a live CMRL ticketing or payment service.

## Backend project

Import this GitHub repository in Vercel. Use **backend** as the Root Directory
and **FastAPI** as the preset (the application is exported from main.py).
The backend's vercel.json chooses Singapore, close to the Neon database.

Use the Vercel Hobby plan for personal non-commercial prototype use if eligible.
The existing Neon production database has the current MetroFlex schema and fare
data. Do not run the old upgrade or seed scripts automatically at deployment.

In Neon, use Connect to copy the pooled connection string for the production
branch, database neondb. Keep the entire value private. Set these environment
variables in the backend Vercel project only:

- DATABASE_URL — pooled PostgreSQL URI with sslmode=require (or stronger).
- METROFLEX_JWT_SECRET, METROFLEX_TICKET_SECRET, METROFLEX_ADMIN_SECRET,
  METROFLEX_SECURITY_SECRET — each a separate random secret (at least 43 characters).
- METROFLEX_PAYMENT_MODE — simulated initially. Set razorpay_test only if the
  associated Razorpay test-mode keys and networking settings are configured.
- RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET — optional, Test Mode only. Never use
  live-mode keys in this demonstration.
- METROFLEX_ALLOWED_ORIGINS — optional comma-separated exact HTTPS origins
  (no wildcard). Not necessary with a same-origin frontend proxy.

Generate four independently random values in a trusted local terminal:
`python -c "import secrets; [print(secrets.token_urlsafe(48)) for _ in range(4)]"`

Never commit these values or share them in chat. Set them for the Production
environment only; use separate Neon branches and credentials for previews.
Re-deploy after changing any Vercel environment variable.

After deployment, test /health, /health/database and /stations. A successful
database health check must return HTTP 200 and status connected. /docs exposes
FastAPI's API documentation. Do not use a browser or frontend to directly
access the PostgreSQL database. The frontend should retain its existing /api
same-origin routing and forward requests to the deployed backend.

Local development still uses the existing backend/.env DB_USER, DB_PASSWORD,
DB_HOST, DB_PORT and DB_NAME variables when DATABASE_URL is absent.
Use a direct (non-pooled) Neon connection for migrations, not the runtime URL.
Admin accounts remain deliberately empty until securely provisioned from a
trusted terminal; there is no public administrator registration.

## Offline checks

From a local terminal in the backend directory, install development dependencies
with `python -m pip install -r requirements-dev.txt`, then run
`python -m unittest discover -v`. The configuration smoke test uses an
intentionally non-working dummy database URI; it verifies application startup,
HTTP health and strict CORS without contacting the cloud database.
