# MetroFlex Phase 14 — Razorpay Test Mode checkout

This incremental update is for the existing Phase 13 project.
It adds a test payment provider, persistent checkout orders, and a payment-history screen.
It keeps dynamic fares, the signed QR ticket, virtual gates, no-refund policy and the existing local simulator.

## Step 1: Back up and install

- Stop both servers (Ctrl+C).
- Back up your existing files and PostgreSQL database. For example, if your
  database/user are metroflex and metroflex_user, with pg_dump in PATH:

    pg_dump -U metroflex_user -d metroflex -F c -f "F:\MetroFlex\metroflex_before_phase14.dump"

  Use your actual database/user if different. Keep the database backup and .env private.
- Extract the ZIP into F:\MetroFlex. Merge the backend and frontend directories and replace included files.
- In PowerShell:

    cd F:\MetroFlex\backend
    .\.venv\Scripts\Activate.ps1
    python init_gateway_db.py
    python -m unittest test_gateway_rules test_ticket_security test_gate_rules test_route_rules test_modification_rules test_fare_data -v

  The migration adds the booking payment-provider column, broadens the existing
  provider check constraint to allow razorpay_test, and creates gateway_orders.
  It preserves existing tickets/payments and is repeatable. If the script errors,
  stop and send the error (not your secrets). No DB reset is required.

- At the end of your EXISTING backend/main.py, add these two lines once:

    from payments_api import router as payments_router
    app.include_router(payments_router)

  Do not replace the rest of main.py. No new Python or Node packages are needed.

## Step 2: Enable Razorpay Test Mode

1. Sign in at https://dashboard.razorpay.com/ (create an account if necessary).
2. Select Test Mode, not Live Mode. Availability of test payment methods depends
   on your account configuration. If asked for live business activation or KYC,
   do not impersonate CMRL or submit fake business details; continue with the
   local simulator if test access is unavailable.
3. In Account & Settings → Websites & API keys, generate Test Mode keys.
   The Key ID begins with rzp_test_. Keep the Key Secret private.
4. Configure automatic payment capture in the test dashboard if needed
   (Account & Settings → Payment Capture). Only captured payments are applied.
5. Run:

    python configure_gateway.py

   Enter the test Key ID at the prompt, then the test Key Secret (hidden input).
   The script updates only three settings in your existing backend/.env.
   Do NOT share secrets in chat, screenshots, source control, frontend files or Swagger.

   To switch back to the existing offline simulator later:

    python configure_gateway.py --simulated

   Restart FastAPI after switching modes. Existing test orders remain in the
   database; switch back to the same test keys to reconcile them.

## Step 3: Run the app

Backend:

    python -m uvicorn main:app --reload

In a second terminal:

    cd F:\MetroFlex\frontend
    npm test
    npm run dev

Visit http://127.0.0.1:5173 and sign in.
If test keys are unavailable, keep local simulator mode. Test Mode rejects live
keys, and positive-fare direct simulated booking/upgrade requests are blocked
when the test provider is configured. A zero-additional-fare change remains free.

## Step 4: Verify provider integration (requires internet and your own test keys)

- Book Airport → Guindy; display ₹24 using the existing discounted fare.
- Choose Pay in Razorpay Test Mode. Use Razorpay's official dummy test
  details from its integration documentation. Never enter actual card/payment details.
  Example public domestic test card: 4100 2800 0000 1007, a future expiry date,
  random 3-digit CVV, and the mock Success action when shown. Payment methods
  have account-dependent availability.
- Confirm that a ticket appears only after the backend verifies the matching
  provider order, HMAC signature, captured status, amount and currency.
- Change to Central: only ₹8 additional is due; the current ticket remains
  unchanged until verification. Check new QR version and paid total of ₹32.
- Change back to Guindy: no refund and no additional payment. Change back to
  Central: no double charge.
- Open Payments: inspect provider order, payment ID and status.
- Close a checkout without paying: no ticket/change is issued. Resume the
  existing provider order or check status from Payments. Test failure also
  must not issue a ticket. If a payment was authorized but not captured, use
  Check status after it captures.
- Confirm that only Test Mode transactions appear in the Razorpay dashboard.

## Recovery and scope

- The app uses server-created orders and authenticated provider polling. The
  backend stores the order, user, fare and intended change before exposing
  checkout. One active booking intent is reused for matching route/fare; one
  active top-up awaits payment per ticket version. Duplicate callbacks
  cannot issue duplicate tickets or charge the fare ledger twice.
- Closing an unpaid order closes the local intent only; it does not cancel a
  Razorpay order. Do not reuse an old checkout window. A late captured payment
  on a stale, mismatched, completed or expired journey is marked Needs review
  rather than altering a ticket. There is no automatic refund or live money.
- If a browser callback is lost, sign in and use Payments → Check status.
  Requests to the authenticated provider API independently confirm the captured
  order, amount, currency and refund status. Only trusted provider data is
  accepted; a bad callback signature is rejected.
- MetroFlex does not initiate refunds. Razorpay's own sandbox lifecycle may
  mark uncaptured transactions refunded; those are not passenger refunds
  from MetroFlex. A provider-reported refund is marked for review.
- No live payment support. No webhook receiver or automated reconciliation
  worker in this local demo; payment recovery is manual via Check status.
  The app uses Razorpay-hosted Checkout rather than collecting card details.
  Never deploy as real ticketing/payment infrastructure. Production requires
  business approval, legal/refund policy, webhook verification, operational
  reconciliation, monitoring and security hardening.
- A provider order left unpaid by an ambiguous order-creation failure may
  remain in the sandbox dashboard. No checkout is exposed before a successful
  local database commit, so it cannot issue a MetroFlex ticket.

## Tests

- 10 new backend gateway unit tests, plus the previous 66 backend tests.
- 17 frontend unit tests and production build.
- FastAPI with an isolated PostgreSQL 16 database and mocked provider:
  migration from Phase 13, repeated migration, old data retention, concurrent
  order requests/callbacks, signature/ownership/amount verification,
  failed/authorized/captured cases, review, stale top-up, no refunds.
- React browser workflow with the actual FastAPI/database logic and mocked
  Razorpay checkout/provider: booking, ₹8 top-up, no-refund modification,
  dismissal recovery, capture polling, payment history, mobile and local sim.
- A real Razorpay Test Mode checkout has not yet been tested using your own
  account. Account-specific dashboard and browser behavior still need verification.

Official references:
https://razorpay.com/docs/payments/payment-gateway/web-integration/standard/integration-steps/
https://razorpay.com/docs/payments/set-up/
https://razorpay.com/docs/payments/payment-gateway/quick-integration/integration-steps/
