# MetroFlex Phase 13 — Scannable QR tickets

Incremental update for an existing Phase 12 MetroFlex installation.
It retains the existing React design, FastAPI application, PostgreSQL data,
signed QR format, ticket-version rules, and non-refundable fare policy.

## Install on Windows

1. Stop both servers with Ctrl+C. Back up any custom changes to the files
   included in this ZIP.
2. Extract into F:\MetroFlex, merging the backend and frontend folders
   and replacing the included files.
3. In the backend terminal:

    cd F:\MetroFlex\backend
    .\.venv\Scripts\Activate.ps1
    python -m unittest test_ticket_security test_gate_rules test_route_rules test_modification_rules test_fare_data -v
    python -m uvicorn main:app --reload

4. In the frontend terminal:

    cd F:\MetroFlex\frontend
    npm install
    npm test
    npm run dev

   The only new dependency is jsqr 1.4.0 (included in package-lock.json).
   No Python packages, database migrations, or environment changes are needed.

## Test the feature

1. Open http://127.0.0.1:5173, sign in and book a new Airport → Guindy demo ticket.
2. Go to My journeys and click Download QR ticket (PNG). Save the version-1 file.
3. Open the virtual gate simulator, select the corresponding ticket, choose
   Entry gate and Airport. Choose Scan QR, then Upload QR image and select the
   downloaded PNG.
4. When the UI says QR read. Ready for validation, click Validate scanned entry.
   Entry should be accepted.
5. Back in My journeys, change the destination to Central and complete the
   simulated additional fare payment. Download the new version-2 PNG.
6. Open Exit gate at Central. Upload the original v1 PNG and validate. Expect
   SUPERSEDED TICKET. Upload the latest v2 PNG and try an exit beyond Central;
   expect rejection. Choose Central or a permitted intermediate stop and
   validate; expect acceptance, no refund.
7. Try validating the same QR again after completion. Expect EXIT NOT ALLOWED.
8. To test the camera, display an active ticket PNG on another screen, select
   its matching ticket in the scanner, click Start camera and allow camera
   access. Hold the QR clearly in frame. Once read, the camera stops; click the
   validation button to submit. Uploading a PNG remains available if camera
   permission, browser or lighting prevents scanning.

The "Current QR" and captured-QR modes remain available for simulator testing.
A scanned ticket must match the selected passenger ticket. The new optional
expected_ticket_id request property enforces this on the backend, while
preserving compatibility with earlier Swagger requests.

## Privacy and safeguards

PNG/JPEG/WebP images (up to 12 MB) are decoded locally in the browser. The image
and video never need to be uploaded; only the decoded signed payload and gate
context are sent for validation. A QR format check is not authentication:
the server checks signatures, ownership, expiry, current version, status,
paid fare and route. The camera uses no audio and stops on scan, manual stop
or leaving the scanner. The scanner is owner-authenticated and is not a
standalone staff terminal or a real AFC gate.

The ticket PNG is explicitly marked DEMO ONLY - NOT A VALID CMRL TICKET.
Downloaded images are intentionally saved on the user's device; protect them
as you would any ticket. Old versions are invalid after a confirmed change.
Completed ticket replays, wrong tickets, expired or modified signatures, and
off-route exits remain rejected. No refunds are issued by the simulator.

## Verification

- 66 backend unit/data/security tests passed (including 2 new identity checks).
- 12 frontend unit tests passed.
- Production frontend build passed.
- Browser workflow tested with real signed demo QR images and a mocked API
  using the existing signature/route/gate validation helpers. PNG export,
  blank image rejection, decoding, simulated webcam stream and track release,
  old QR rejection, mismatched ticket rejection, off-route and replay rejection,
  permitted early exit, mobile layout and permission-denied handling passed.
- Live PostgreSQL/API operation and physical webcam permission/optics must be
  checked on your own installation.
