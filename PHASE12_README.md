# MetroFlex Phase 12 — Non-refundable ticketing and route-aware exits

This incremental patch assumes Phases 6–11 are already installed.
It does not replace your database, .env, station/fare datasets, or dependency files.

## Installation (Windows PowerShell)

1. Stop both the backend and frontend with Ctrl+C.
2. Back up any custom edits to the files included in this archive.
3. Extract this ZIP into the existing F:\MetroFlex folder and replace the files when prompted. The backend and frontend directories should merge into their existing folders.
4. In a PowerShell terminal run:

    cd F:\MetroFlex\backend
    .\.venv\Scripts\Activate.ps1
    python -m unittest test_fare_data test_gate_rules test_modification_rules test_route_rules -v
    python -m uvicorn main:app --reload

5. In another terminal run:

    cd F:\MetroFlex\frontend
    npm test
    npm run dev

No new packages or database migrations are required. If Phase 11 has not been installed, install it first and follow its npm setup instructions.

## New rules

- Exit at the booked destination or any intermediate station on the selected route: accepted; no refund.
- Exit beyond the booked destination or outside that route: rejected.
- Exit at the original source: rejected.
- Early exit completes the ticket and records the actual exit station in gate history.
- A change to a higher fare charges only the amount above net fare already paid.
- A change to a lower or equal fare does not refund any money.
- Historical records are retained. No new ticket-modification or early-exit refund transactions are initiated.
- A completed, expired, superseded or otherwise invalid ticket remains subject to existing gate restrictions.

## Try these scenarios in the passenger frontend or Swagger

Use new tickets for independent scenarios; completed tickets cannot be reused.
Confirm station IDs using GET /stations.

1. Book Airport → Guindy at the discounted demo fare of ₹24. Enter at Airport.
2. Attempt exit at Little Mount (beyond Guindy). Expect rejection: EXIT_STATION_NOT_ON_BOOKED_ROUTE.
3. Attempt exit at Alandur. Expect acceptance, early_exit: true, refund_paise: 0, paid_fare_paise: 2400.
4. Book another Airport → Central ticket at ₹32. Change destination to Guindy (₹24). No refund, and paid fare stays ₹32.
5. Change that same active ticket back to Central. No extra payment, because ₹32 has already been paid.
6. On a new Airport → Guindy ticket (₹24), change to Central (₹32). Expect an additional ₹8 payment.
7. Verify the gate accepts the latest version only and shows exits on the updated route.

The allowed-exits endpoint is GET /gates/allowed-exits/{ticket_id} and requires passenger authentication.

## Route model and limitations

The simulator selects a shortest-hop route on a station graph built from the existing 51 station codes. Ties use stable station-code ordering. It does not know which train or route a passenger actually travelled; other possible routes can therefore be rejected. If no route can be resolved, only the booked destination is accepted. Both gates and payments remain local simulations. This non-refundable policy is a MetroFlex design choice, not an assertion of official CMRL policy.

Topology references:
- https://chennaimetrorail.org/bd-category/business-development/to-know-station-wise/
- https://ta.chennaimetrorail.org/wp-content/uploads/sites/2/2026/11/Sep-Oct-2026-Newsletter-Final.pdf

Verification: 53 backend rule/data tests, 8 frontend API unit tests, production frontend build, and browser checks against a mocked API passed in the development environment. Live PostgreSQL/API integration on your Windows installation still needs testing.
