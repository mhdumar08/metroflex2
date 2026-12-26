# MetroFlex Phase 9: Virtual AFC gate simulator

Extract this ZIP into the existing MetroFlex project root. It adds new files only and reuses your existing passenger auth, tickets, fare data and ticket signing secret. No new Python packages are required.

## Installation (PowerShell)

    cd F:\MetroFlex\backend
    .\.venv\Scripts\Activate.ps1
    python init_gate_db.py
    python -m unittest test_gate_rules -v

Add at the end of main.py:

    from gates_api import router as gates_router
    app.include_router(gates_router)

Restart the backend:

    python -m uvicorn main:app --reload

Visit http://127.0.0.1:8000/docs. Log in and authorize Swagger again if needed.

## Test the first entry scan

1. GET /tickets: locate the previously issued Airport to Guindy ticket. If expired, book a fresh ticket with a new booking_reference.
2. GET /tickets/{ticket_id}/qr-payload: enter that ticket's UUID; copy only the value of "payload" (begins METROFLEX-DEMO:, do not copy surrounding quotes).
3. POST /gates/entry: request JSON:

       {
         "station_id": 1,
         "qr_payload": "<paste actual payload>"
       }

   Use Station ID 1 only if GET /stations confirms this is Airport. Expect 200; accepted=true, status=entered, version=1. Your ticket has physically entered no gate: this is a local simulation.
4. Repeat the entry request: expect 409 ENTRY_NOT_ALLOWED. GET /gates/events should show the accepted entry and rejected duplicate scan; a second entry does not change the ticket.
5. STOP HERE using your main test ticket, because phase 10 will modify the destination DURING the ongoing journey. You can use a different newly booked ticket to test exit if desired.
6. For a separate completed-journey test: use the same current QR payload with POST /gates/exit and station_id=5 (Guindy, if ID matches). Expect 200 completed. Repeat: expect 409. Try exit at an incorrect destination before completing: expect 409 INCORRECT_EXIT_STATION. QR retrieval for a completed ticket is rejected.

## Behavior and limitations

- Signed MetroFlex demo tokens only, with signature, issuer, audience, purpose, expiry and version checked; actual CMRL QR codes are not supported.
- Passenger auth is required, and ticket ownership is checked for every request. The user explicitly chooses virtual gate station for local testing; a production gate would need separately authenticated station-bound hardware or operator credentials.
- A PostgreSQL row lock serializes ticket scan state changes, and accepted gate events are committed with the status update. Known signed, owned ticket rule rejections are recorded in the gate_events table; malformed/expired QR payloads and unknown stations/tickets are rejected without a gate event.
- Entry is allowed only at original source, exit only at current destination, and the server enforces that simulated net payment covers current fare. An old version is rejected even if its signature is authentic. Repeated scans do not change state twice.
- The prototype uses a 120-minute maximum journey time from successful entry, plus the existing 24-hour overall ticket expiry. Expired/over-time requests are rejected and would need a future operator workflow; status is not automatically rewritten as expired. These are prototype policy choices rather than authoritative CMRL operating rules.
- No physical gate is controlled and no actual payment is made. The next phase will use the same row lock to apply the destination change and update fare and ticket version.
- 13 pure rule unit tests passed and all Python files compile. PostgreSQL transactions and live API integration must be tested on your existing laptop. Keep bearer tokens and QR payloads private.
