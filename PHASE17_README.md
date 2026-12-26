# MetroFlex — Phase 17: Passenger Notifications and Digital Receipts

This is an incremental update for a working Phase 16 installation. It
adds an authenticated passenger inbox, persisted read/unread state, and
downloadable PDFs of successful demonstration fare payments. The existing
network map, ticket booking, QR, modification, gate rules, Razorpay Test
Mode and read-only administration console are preserved.

## 1. Install on Windows

Stop the backend and frontend (Ctrl+C). Back up your existing project and
database. In particular, preserve backend/main.py, frontend/src/main.jsx,
and frontend/src/api.js if you have edited them yourself since Phase 16.

Extract MetroFlex_Phase17.zip directly into F:\MetroFlex, preserving the
backend and frontend folder structure. Replace frontend/src/main.jsx and
frontend/src/api.js with the supplied Phase 17 versions (or merge the
small changes into your customized versions). All other application files
in the ZIP are new.

Open PowerShell:

```powershell
cd F:\MetroFlex\backend
.\.venv\Scripts\Activate.ps1
python init_notification_db.py
```

Expected result:

```text
Passenger notifications table is ready. Existing project data unchanged.
```

It creates the passenger_notifications table only. It is safe to re-run.
Existing tickets, fares, payments, modifications, passenger accounts and
gate records are not modified. No database reset, reseeding or separate
worker is needed. ReportLab is the same existing dependency used for QR
tickets in earlier phases; no additional npm or Python packages are
required for a working Phase 16 installation.

## 2. Register the routers

Open F:\MetroFlex\backend\main.py. After the existing FastAPI application
and earlier router registrations, add these four lines exactly once:

```python
from notifications_api import router as notifications_router
from receipts_api import router as receipts_router
app.include_router(notifications_router)
app.include_router(receipts_router)
```

Keep all previous routers, including the admin and network routers.

Restart the backend:

```powershell
python -m uvicorn main:app --reload
```

Start the frontend in a separate terminal:

```powershell
cd F:\MetroFlex\frontend
npm run dev
```

Open http://127.0.0.1:5173/ (or the actual port printed by Vite) and sign
in as a passenger. The admin portal is still at
http://127.0.0.1:5173/admin.

## 3. Notification centre

Select **Notifications & receipts** in the passenger navigation.

The portal automatically checks committed source records when you sign in,
after ticket/payment/gate updates and approximately every 30 seconds while
signed in. **Check now** requests another check immediately.

- Confirmed booking: from a successful booking fare ledger entry.
- Additional fare: from a successful destination top-up ledger entry.
- Destination change: from the committed modification record, whether or not
  an additional fare was due.
- Journey completion: from an accepted virtual exit event, including
  early exit without refunds.
- Validity warning: created when a check detects a valid ticket or journey
  within 30 minutes of its effective deadline.
- Validity ended: created when a check detects the expired ticket or
  elapsed modeled journey time limit. Does not change ticket state itself.

For an entered journey, the earlier of the absolute ticket expiry and
the existing 120-minute journey limit is used. At exactly the journey
time boundary the existing gate rule remains authoritative. A completed
or cancelled ticket does not generate a new expiry warning.

Recent records from the first 90-day lookback are projected when you
first sign in. The inbox lists the most recent 90 days of events, with
20 per page. Backfill is bounded to 150 unprojected records per source
category per check; exceptionally large histories finish over further
checks. Rows are deduplicated by passenger and immutable event key, and
stored read timestamps persist between sessions and devices. Older
notification rows are retained in PostgreSQL but hidden from the inbox.
A warning is timestamped when detected; a past expiry alert refers to
the recorded deadline. A historical notification is not a current ticket
status, so verify the latest ticket before travelling.

Use **Unread**, **Mark read**, or **Mark all read**. A new event after
marking all read remains unread. A notification can open its ticket if
the ticket is included in the current passenger list (up to the existing
100-ticket history limit). Notifications with payment references also
offer a PDF receipt.

These are in-app notifications only. No email, SMS, browser push, real
train tracking or background delivery when signed out was added. A
warning can be missed if no portal check happens during the warning
window. On your next check, an expired ticket can produce the expiry alert.

## 4. Download a digital receipt

Choose **Digital receipts** under Notifications & receipts. Alternatively,
select a ticket in **My journeys** and choose **Fare receipts**.

Each receipt represents one successful booking or additional-fare payment
ledger entry. It includes:

- Internal payment/receipt and ticket references.
- Payment event amount in INR with exact paise; provider is local simulator
  or Razorpay Test Mode.
- Recorded payment time in IST.
- Original booking route or linked historical destination modification
  (the destination at that payment event, not the latest ticket state).
- Fare type and ticket version at that event.
- Clear demonstration-only disclaimer.

Choose **Download PDF**. A PDF is generated on demand and downloaded directly
through the authenticated API. It is not a tax invoice, official CMRL receipt,
valid ticket, real settlement document or proof of actual money charged.
A missing/ambiguous historical modification link is explicitly identified
rather than using the current destination as a substitute.

Only successful booking and adjustment ledger rows are eligible. Pending,
failed, refund entries and provider orders which are not applied to the
fare ledger do not get receipts. Creating a receipt does not initiate a
payment, change a ticket, or process a refund. All existing no-refund and
virtual-gate restrictions remain in effect.

## 5. Verify with Swagger

Open http://127.0.0.1:8000/docs. Log in on POST /auth/login and authorize
using the existing passenger bearer-token scheme. Admin credentials do
not grant access to passenger notifications and receipts.

**Passenger notifications**:
- POST /notifications/sync - project new eligible events and return unread count.
- GET /notifications - paginated list (unread_only, limit, offset).
- POST /notifications/{notification_id}/read - mark your own item as read.
- POST /notifications/read-all - mark current 90-day inbox as read.

**Passenger digital receipts**:
- GET /receipts - list your successful booking/adjustment payments.
  Optional ticket_id, limit and offset.
- GET /receipts/{payment_id}/pdf - download the PDF for a successful payment
  belonging to your account. Use the receipt list's id.

Expected unauthenticated requests: HTTP 401. Requests for another passenger's
notification or receipt ID: HTTP 404. Another passenger's ticket receipt
filter returns an empty list. All responses are intended for the owner's
session; no payment secrets, QR payloads or other passenger profiles are
exposed.

## 6. Scope and testing

This update was developed from the delivered Phase 6-16 sources. It uses
your existing station names, immutable payment and modification records,
and committed gate activity without duplicating or altering the fare ledger.
In-app projection and receipt rendering are local prototype functionality,
not a verified live financial or CMRL service.

The test environment used a separate PostgreSQL database seeded with the
existing 51-station dataset, with minimal test stand-ins for the original
local database/station/fare modules. It did not access your Windows database,
credentials, or actual Razorpay account. Razorpay receipt coverage used a
fixture representing an already committed test-mode ledger entry, rather
than making a new external provider payment.

Backend unit/regression suite (including the previous phases): 117 tests.
Frontend suite: 35 tests. To run the new backend tests specifically:

```powershell
python -m unittest test_notification_rules
```

In frontend:

```powershell
npm test
npm run build
```

Integration checks exercised first login backfill, repeat and concurrent
synchronization without duplicates, warning and deadline behavior, durable
mark-read and mark-all-read, another passenger's access denial, pending/failed
ledger exclusion, no source ledger writes during notifications or downloads,
historical route preservation through multiple destination modifications,
early exit and PDF extraction/rendering. Browser checks covered navigation,
inbox filters, marking read, receipt PDF download, ticket-specific receipt
filtering, mobile layout and Phase 15/16 admin/network regression.
