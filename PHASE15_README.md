# MetroFlex — Phase 15: Admin Dashboard and Revenue Analytics

This is an incremental update for the MetroFlex Phase 14 project. It is a
read-only, independent student demonstration, not an official CMRL product.
It uses your existing PostgreSQL records. It does not seed extra tickets,
change passenger passwords, change fare or gate rules, create refunds, or
process live payments.

## 1. Install the update

Stop the running FastAPI and Vite terminals (Ctrl+C). Back up your existing
project files, especially frontend/src/main.jsx and backend/main.py, and your
database before installing. If you have made your own changes to
frontend/src/main.jsx after Phase 14, merge the small Phase 15 changes rather
than overwriting them.

Extract MetroFlex_Phase15.zip directly into F:\MetroFlex, preserving the
backend and frontend folder structure. Do not extract it into a second nested
MetroFlex folder. Only frontend/src/main.jsx replaces an existing file; all
other application files are new.

In PowerShell:
```powershell
cd F:\MetroFlex\backend
.\.venv\Scripts\Activate.ps1
python init_admin_db.py
python configure_admin.py
```

The initializer creates only the admin_accounts table, and can be run again
safely. Provision an administrator by entering its email, full name and a
unique password of 14–128 characters. The password prompt does not show
typed characters. A separate secret is generated in your existing backend/.env
if necessary. Keep that file and your password private. Do not publish them
to GitHub or share them in chat. No extra dependencies are required if Phases
6–14 are installed.

## 2. Register the admin router

Open F:\MetroFlex\backend\main.py in your editor. After the existing
`app = FastAPI(...)` and existing router registrations, add these two lines
exactly once:

```python
from admin_api import router as admin_router
app.include_router(admin_router)
```

Keep all previous routers, middleware and application settings intact.

Restart the backend:
```powershell
python -m uvicorn main:app --reload
```

A separate terminal:
```powershell
cd F:\MetroFlex\frontend
npm run dev
```

Open http://127.0.0.1:5173/admin (or use the actual port printed by Vite).
Sign in with the admin credentials created above. The normal passenger
portal remains at http://127.0.0.1:5173/.

## 3. Dashboard features

- Gross demo collections: successful booking payments plus successful
  additional-fare payments. Amounts are stored in integer paise and displayed
  in INR. This is not real revenue or a settlement report.
- Separate local simulated and Razorpay Test Mode collection totals.
  Pending and failed ledger payments and unverified gateway orders never
  increase collections. Historical successful refund ledger entries reduce
  the net total; the dashboard neither initiates nor allows refunds.
- Daily collection chart and exact daily values, date shortcuts and custom
  inclusive date filters (1–90 days, Asia/Kolkata time zone).
- CSV export with dates, exact integer paise, booking/modification counts and
  recorded gate activity.
- Original booking routes, tickets issued, paid and free destination changes,
  accepted entries/exits, early exits without refunds, rejection reasons and
  recorded scan acceptance rate. These are virtual gate events already
  recorded in the database, not every attempted scan or a live passenger
  counter.
- All-time ticket-state snapshot: unexpired valid issued tickets and entered
  tickets still within the journey time limit are counted active; other states
  are listed separately. Activity counts are by event creation time; ticket
  activity shows the latest stored status/version, rather than reconstructing
  historical snapshots.
- Activity pages for tickets, payments, modifications, gate events and
  Razorpay test orders. Results are paginated. Review-order counts reflect
  the latest order state, not cash received. The current all-time review queue
  count is shown separately from the selected period.

The old no-refund, early-exit and beyond-destination restrictions remain
unchanged. Passenger profiles, password hashes, raw QR payloads and gateway
proofs/credentials are excluded from reporting responses.

## 4. Validate in Swagger

Open http://127.0.0.1:8000/docs. Find **Admin (read only)**:

- POST /admin/login: enter the admin email and password; copy the access_token.
- Authorize using the **MetroFlexAdminBearer** scheme (paste only the token).
- GET /admin/me: confirms read_only_admin.
- GET /admin/analytics: optionally use from_date and to_date as YYYY-MM-DD.
- GET /admin/activity/{category}: tickets, payments, modifications, gates,
  orders. Optional limit (1–100), offset (0–100000), from_date, to_date.

Unregistered or passenger bearer tokens must be rejected (401). Admin tokens
must not work in passenger APIs. Admin accounts are created locally only, with
a separate JWT key and short 20-minute sessions. Signing out clears the admin
token from browser memory; the token otherwise expires after 20 minutes unless
revoked through the CLI. There is no browser storage of admin credentials.

If the dashboard is empty, include the dates when your earlier tickets were
issued or complete a fresh demo booking and refresh. If a Razorpay test order
is only created but has not been verified/applied, its expected amount is not
a successful collection.

## 5. Admin account maintenance

Run from the activated backend terminal:
```powershell
python configure_admin.py --reset-password
python configure_admin.py --disable
python configure_admin.py --enable
```
Supply the admin email when prompted. Reset, disable and enable revoke existing
sessions by changing the session version. The password change prompt is hidden.

## 6. Scope and test notes

The update was developed against the recovered Phase 6–14 project modules.
Backend and frontend unit/regression tests, a production frontend build, and
an isolated PostgreSQL integration check were used. The PostgreSQL check used
test fixtures and the existing ticket/payment/modification/gate/provider models
with minimal stand-ins for the original local station/fare/database modules.
Your own Windows database and edits were not accessed or modified.

This is a local read-only prototype. No live CMRL integration, real fare
collections, refunds, settlement reconciliation, privileged write actions,
MFA, or admin access audit logs were added. The small development login
throttle is process-local, not production-grade. A public deployment would need
HTTPS, secure secret management, stronger access controls, shared rate
limiting, session revocation, operational monitoring and security review.

Verification completed: 99 backend unit/regression tests, 22 frontend tests,
Vite production build, isolated PostgreSQL accounting/authentication/activity
checks, and Chromium login, date filter, CSV, five activity categories,
responsive viewport and sign-out checks.
