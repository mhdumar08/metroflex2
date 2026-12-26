# MetroFlex Phase 10: Flexible destination changes

Extract the ZIP into F:\MetroFlex. This adds new backend files only. It preserves the existing accounts, tickets, fare matrix, payment ledger, and virtual gates.

## Install

    cd F:\MetroFlex\backend
    .\.venv\Scripts\Activate.ps1
    python init_modification_db.py
    python -m unittest test_modification_rules -v

There are no additional Python packages. Append to main.py:

    from modifications_api import router as modifications_router
    app.include_router(modifications_router)

Restart Uvicorn and visit http://127.0.0.1:8000/docs. Reauthorize Swagger if necessary. Existing gate module required.

## Demonstrate the flexible ticket

1. Find your active Airport (1) to Guindy (5) ticket using GET /tickets. If the 120-minute journey time or ticket expiry has elapsed, book a new ticket with a fresh booking_reference, obtain the QR payload and enter at Airport using POST /gates/entry. Verify station IDs with GET /stations.
2. Before modifying, retain the original QR payload privately for the superseded-version test.
3. POST /tickets/{ticket_id}/modification-quote with:

       {"new_destination_id":14}

   If station 14 is Central Metro, expected: previous_fare_paise 2400, new_fare_paise 3200, additional_payment_paise 800, current_version 1. Check the response and do not assume IDs/version if different.
4. POST /tickets/{ticket_id}/modify with:

       {
         "new_destination_id": 14,
         "expected_version": 1,
         "expected_new_fare_paise": 3200,
         "modification_reference": "8f4d7732-4fe0-4e3c-a6d7-4966bbde9833",
         "simulated_payment": "success"
       }

   Expected 201: previous version 1, new version 2, paid_after_paise 3200, additional_payment_paise 800. Existing payment and ticket records remain. Repeat this precise request with the same reference to obtain 200 and the same audit entry without another simulated charge. For a different change, use a new UUID (PowerShell: [guid]::NewGuid().ToString()) and the latest quote.
5. GET /tickets/{ticket_id} should now show destination_id 14, current_fare_paise 3200, paid_fare_paise 3200, state entered, version 2. Original ticket UUID, original destination and original timestamps stay unchanged.
6. GET /tickets/{ticket_id}/qr-payload to retrieve the new version 2 QR payload.
7. Test virtual exit at station 14 using the original version 1 payload. Expected 409 SUPERSEDED_TICKET. Test the new payload at station 5 before completing: expected 409 INCORRECT_EXIT_STATION. Finally, use the new payload and station_id 14: expected 200 completed. Repeated exit is rejected.
8. Review GET /tickets/{ticket_id}/modifications and GET /gates/events for audit history. Do not share signed QR payloads or access tokens.

## Fare policy and transaction behavior

The supplied fare matrix determines the fare from original source to proposed destination, preserving the ticket's fare type. The API calculates the fare itself; expected_version and expected_new_fare_paise are confirmation guards, not prices trusted from the client. A PostgreSQL row lock serializes changes and virtual gate scans. Any necessary successful simulated payment and the updated ticket/version/audit record are committed in one database transaction. Failed simulated settlement, stale quotes, expired tickets and completed/cancelled journeys leave ticket and payment records unchanged. No real charges.

Demo refund policy (not CMRL policy): before entry a lower fare can simulate a refund of the surplus; after entry the system records a potential review amount but keeps the existing net payment. A refund-review amount is a historical snapshot, not a payout or approval request; no refund-approval workflow is implemented. Subsequent changes calculate against the net amount already paid rather than the previous price, avoiding extra charges after downgrades. Actual refund eligibility would need an operator's policy and proof of travel. The prototype has no live train position or route-progress tracking; it only checks time and station at entry/exit. No external CMRL system integration is attempted.

16 pure modification/gate-rule tests passed, including upgrades, downgrades, failed settlements, stale quotes, unchanged destinations, net-paid accounting, expiry and version-aware exits. Python syntax compiled. PostgreSQL/HTTP integration must be tested on the user's laptop. Keep the system local and use simulated payments only.
