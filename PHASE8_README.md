# MetroFlex Phase 8: authenticated prototype ticket booking

This ZIP adds new backend files to your existing MetroFlex project. It does not replace the working authentication, fare, or database modules. It creates only tickets and payments tables.

## Installation in PowerShell

Extract into F:\MetroFlex. Stop the existing Uvicorn server temporarily if it is running (Ctrl+C). Open a terminal:

    cd F:\MetroFlex\backend
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements-ticket.txt
    python configure_ticketing.py
    python init_ticket_db.py
    python -m unittest test_ticket_security -v

The configuration script creates a separate random ticket signing secret in your existing backend/.env without printing it. The table initializer uses your existing SQLAlchemy engine, and does not reset any tables or data.

Add these two lines at the very end of main.py:

    from tickets_api import router as tickets_router
    app.include_router(tickets_router)

Save and run:

    python -m uvicorn main:app --reload

Visit http://127.0.0.1:8000/docs, log in again if necessary and authorize Swagger with the access token.

## Test a successful booking

Get actual IDs for Airport and Guindy via GET /stations. Assuming IDs 1 and 5, use POST /tickets/book:

    {
      "source_id": 1,
      "destination_id": 5,
      "fare_type": "discounted",
      "booking_reference": "a8217742-7215-4a6d-8409-98aedfcc1043",
      "simulated_payment": "success"
    }

Expected 201: unique ticket id, original/current/paid fare 2400 paise, status issued, version 1, payment_provider simulated and demo_only true. Store the returned ticket id privately for subsequent endpoint testing. Booking uses the authenticated passenger user_id and calculates the amount server-side. The reference is a client-generated UUID unique per new booking; reuse it ONLY to retry the exact same booking. A new UUID can be generated in PowerShell with [guid]::NewGuid().ToString().

Retry the same request using the same reference: expected 200 with the same ticket id and no second payment. Different booking details with the same reference: expected 409. For payment failure test, use a new reference and simulated_payment=failure; expected 402 and no issued ticket/payment record. Booking the same station twice is rejected with 400.

GET /tickets lists only your tickets. GET /tickets/{ticket_id} retrieves the ticket if owned by you. GET /tickets/{ticket_id}/qr returns the signed QR as an SVG. Swagger may show this as a downloadable response; save it as an SVG and open the file in a browser. GET /tickets/{ticket_id}/qr-payload returns the text to be used by the future virtual gate. Keep this text private, since it represents an active prototype ticket. QR endpoints reject expired or inactive tickets. An unauthorized user cannot access booking or ticket endpoints; a different logged-in user receives 404 for a ticket they do not own.

## Database verification

    psql -U metroflex_user -d metroflex

    \dt
    SELECT id, source_id, destination_id, status, current_fare_paise, version FROM tickets;
    SELECT ticket_id, amount_paise, provider, status FROM payments;
    \q

A first successful 24-rupee booking produces one ticket and one simulated payment, in the same database transaction.

## Scope and limitations

- Original station IDs/fare API, passenger authentication and the current database schema are retained.
- Signed QR tokens include the unique UUID, version, issued time, expiry, prototype issuer, audience and purpose, but not personal details. The QR is labelled NOT A VALID CMRL TICKET and carries a MetroFlex-specific prefix; it is not a CMRL ticket. Do not test it on actual metro gates.
- The prototype uses a 24-hour ticket expiry from issuance, an internal design choice, not a claim about CMRL's rules. The next phase will add virtual entry/exit, ticket state validation, anti-reuse checks and journey-time limits. A digital signature alone does not prevent copying or replay.
- Payment is simulated explicitly, not linked to any payment service. No real payment or refund occurs. Failed simulated payments do not create a ticket or ledger record yet.
- Eleven unit tests passed for QR token signature, tampering, expiry, version binding, audience, separate secret and SVG rendering. SVG was rendered and visually inspected. The actual PostgreSQL and authenticated API integration require testing on your laptop. Keep this application local until authorization, operational security and payments are production-ready.
