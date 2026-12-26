# MetroFlex — Phase 18: Advanced Security and Fraud Prevention

Incremental update for the working Phase 17 PostgreSQL / FastAPI / React
prototype. It introduces a shared database-backed rate limiter, redacted
security audit events, extra database-level replay protection, strict
request validation, and a read-only administrator security view.

## 1. Install (Windows)

1. Stop both running terminals with Ctrl+C. Back up the project and PostgreSQL
   database first, including backend/.env, main.py and any locally customized
   files. Never share your .env, JWTs, QR secrets or Razorpay keys.
2. Extract MetroFlex_Phase18.zip directly into F:\MetroFlex, preserving the
   backend/frontend folders. Replace the seven existing application files in
   the ZIP (auth_api.py, admin_api.py, gates_api.py, tickets_api.py,
   modifications_api.py, payments_api.py, AdminApp.jsx). If you customized
   them after Phase 17, merge the changes rather than overwriting your work.
   The remaining files are new. The ZIP intentionally does not contain your
   main.py, database.py, models.py, .env, node_modules or database data.
3. In PowerShell:

```powershell
cd F:\MetroFlex\backend
.\.venv\Scripts\Activate.ps1
python init_security_db.py
```

Expected:
```text
Phase 18 security tables and gate uniqueness protection ready. Existing journey and payment data unchanged.
```

The initializer adds two tables (security_events and security_rate_buckets)
and a partial unique index for accepted entry/exit events. It independently
generates METROFLEX_SECURITY_SECRET in the existing backend/.env if absent
and does not print it. It preserves previously configured JWT, QR,
administrator and Razorpay keys. It is repeatable. If it reports duplicate
historical accepted gate events, STOP: back up and investigate those records
before proceeding. No automatic deletion or database reset is performed.

## 2. Activate the middleware and router

Open F:\MetroFlex\backend\main.py. After the existing app and router
registrations, add these lines exactly once (keep all existing routers):

```python
from security_middleware import install_security
from security_api import router as security_router
app.include_router(security_router)
install_security(app)
```

Make sure these execute before the server starts. The middleware is required
for protected endpoints. If you wrote your own exception handlers, merge
them with the security handlers; retain the redacted 422 responses.

Restart the backend:

```powershell
python -m uvicorn main:app --reload --no-proxy-headers
```

The no-proxy-headers option is important for local rate limiting: use the
actual connected peer, not arbitrary forwarded IP headers. This local
configuration assumes direct loopback access or the existing Vite proxy.
Do not expose this development server publicly.

Start the frontend in a separate terminal:
```powershell
cd F:\MetroFlex\frontend
npm run dev
```

No additional Python or npm dependencies are required for a working Phase 17
installation using SQLAlchemy and PostgreSQL.

## 3. Open security monitoring

Visit http://127.0.0.1:5173/admin (or the Vite port printed in your terminal),
sign in with the existing admin account, and select **Security monitoring**.
Date filters use IST. The overview shows high-priority signals, rejected
requests (excluding rate-limit windows), groups of repeated activity, and
one deduplicated rate-limit event per logged rule/subject/window. Filter
the event table by category and severity, and paginate through records.

No event history is fabricated. The new tables start empty and accumulate
security events from Phase 18 activation; earlier ticket and gate activity
remains visible under Activity records. Ordinary successful passenger reads
and successful security monitor reads do not create security events.

## 4. Controls and default limits

| Control | Maximum admissions per fixed window |
|---|---:|
| All tracked requests from one network peer | 300/minute |
| Login requests from one peer, both roles combined | 30/5 minutes |
| Registrations from one peer | 10/5 minutes |
| Login attempts for one passenger account | 6/5 minutes |
| Login attempts for one administrator account | 5/5 minutes |
| Authenticated passenger requests | 180/minute |
| Authenticated administrator requests | 120/minute |
| Virtual entry/exit scans per passenger | 24/minute |
| Payment writes, bookings and destination modifications per passenger | 30/minute |

Limits count attempts, including successful calls. Fixed windows align
to the database clock in UTC; a burst can span a window boundary. Each
counter is updated atomically in PostgreSQL, not held in a worker's memory.
Over-budget requests receive HTTP 429 and a Retry-After header. Wait for
the indicated interval; restarting the server does not clear the counters.
If several limits apply, the first exceeded rule is recorded; the dashboard
does not claim to count every individual throttled request. Because the Vite
proxy shares a network peer, multiple local users share peer-level limits.
This is appropriate for a small local demonstration, not for a real rail
operator.

- Requests from known MetroFlex API paths get correlation IDs, no-store and
  defensive HTTP headers. POST/PUT/PATCH bodies have a 32 KiB cap. A rejected
  validation response does not echo submitted fields.
- Passenger and admin roles remain separate. Database authorization,
  authenticated ownership checks, signed/versioned QR validation and
  ticket row locks remain in use. A unique partial index further ensures a
  ticket cannot have two accepted entry events or two accepted exit events.
- Failed QR signing checks, invalid ticket states, stale QR codes, denied
  access and exit restrictions appear in the security event log.
- Existing Razorpay Test Mode signature, provider order, amount, currency
  and capture checks remain intact. A newly committed review status creates
  a high-priority event; no extra payment is created by logging. Existing
  reconciliation, idempotency and fare accounting are preserved.
- Existing policy remains unchanged: allowed earlier exits get no refund;
  exits beyond the modeled booked route are denied; modifications only
  collect any additional fare above the amount already paid, never refund.
- A review group is shown for at least three non-expiry rejected gate scans
  by a passenger, two high-priority payment signals by a passenger, or five
  rejected logins for a pseudonymized account during the selected period
  (up to ten groups per rule and twenty overall). Incorrect inputs and
  retries may trigger these signals. They are not proof of fraud.

## 5. Test the update yourself

1. Open the admin console normally, then Security monitoring. Confirm
   the navigation, date filters and event table load.
2. Using a disposable test passenger, sign in and book a virtual demo
   ticket. Scan at the correct entry gate, then repeat the same entry.
   The first is accepted; the repeat is rejected.
3. While the ticket is active, modify the destination. An old QR version
   is rejected. Choose a station on the booked route before the destination:
   the early exit succeeds and the refund remains zero.
4. In Swagger, attempt a gate scan with a fabricated dummy payload at least
   twenty characters long. A valid passenger bearer token is required for
   this endpoint. The request is rejected; it is logged as an invalid QR.
5. Use a disposable, nonexistent email in the login endpoint and any dummy
   incorrect password. Six requests are rejected with 401, then the seventh
   receives 429 (unless the window boundary intervenes). Do not lock your
   real admin or passenger account intentionally.
6. Refresh Security monitoring, filter severity High and category Virtual
   gates. View the corresponding event. Passenger tokens cannot read these
   admin endpoints.

Run the pure tests if desired:
```powershell
cd F:\MetroFlex\backend
python -m unittest discover -p "test_*.py"
cd F:\MetroFlex\frontend
npm test
npm run build
```

## 6. Scope, privacy and deployment limitations

This is a rule-based **student prototype**, not an ML fraud predictor or
production security assurance. IP/peer and attempted account identifiers
are represented as keyed HMAC pseudonyms (still potentially personal data,
not anonymization). Only IDs of successfully authenticated actors are
recorded. Request bodies, raw paths, passwords, bearer tokens, QR contents,
payment signatures, provider keys and raw peer addresses are not stored in
the security tables. Do not enable raw request-body logging elsewhere.
Security tables are not tamper-evident. Restrict database access and backups;
establish a retention policy and regularly prune old security rows and
inactive rate buckets with authorized maintenance. There is no automatic
deletion in this phase. The dashboard supports date ranges of up to 90 days.
A changed security secret changes future pseudonyms and rate bucket keys.

When admission counters are unavailable the tracked request fails closed
with 503. Security event writes occur independently after response outcome
is known: if the audit write fails, a safe server warning is emitted rather
than misreporting an already committed fare/payment operation. Audit may
therefore be incomplete during outages; use durable logging/monitoring for
production. There is no permanent account lockout or automatic fraud ban.
A peer or account may be temporarily throttled by legitimate retries or
abusive attempts. Real deployment would need HTTPS, trusted proxy
configuration, MFA/admin access controls, load testing and external
security review. This implementation is not connected to real CMRL gates
or live payments.

## 7. Verification performed

- Backend regression suite: 128 tests passed.
- Frontend regression suite: 35 tests passed; Vite production build passed.
- Disposable PostgreSQL integration: repeatable migration, role separation,
  atomic concurrent rate admission, persistent 429s and safe retry wait,
  body cap/validation response, owner checks, invalid and stale QR, parallel
  replay rejection, earlier/no-refund exit and fare-only modifications,
  mock provider proof/capture mismatch, no duplicate ledger entry,
  one review-transition event, redacted events and admin filters.
- Chromium: signed into the real React admin page against the test API,
  verified the existing overview, security metrics, category/severity
  filtering, and mobile page width.

The test environment used the recovered Phase 17 application sources and
a disposable compatible station/fare schema; it did not connect to your
Windows database or Razorpay account. Follow the local installation and
smoke checks above before considering the phase complete.
