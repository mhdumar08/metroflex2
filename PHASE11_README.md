# MetroFlex Phase 11 — Passenger web application

This package contains a React/Vite passenger portal that uses the real local MetroFlex FastAPI endpoints developed in phases 6–10. It does not replace backend files or make database schema changes.

## Start the existing backend

In VS Code terminal 1:

    cd F:\MetroFlex\backend
    .\.venv\Scripts\Activate.ps1
    python -m uvicorn main:app --reload

Verify http://127.0.0.1:8000/health/database returns connected and Swagger contains all earlier routers.

## Start the frontend

Extract this ZIP into F:\MetroFlex, merging the included frontend directory with the existing empty frontend directory. If existing frontend files have been edited by you, back them up and compare before replacing.

In VS Code terminal 2:

    cd F:\MetroFlex\frontend
    npm ci
    npm test
    npm run dev

Open http://127.0.0.1:5173. Sign in using the test account already created in phase 7, or register a new demo account. No real personal information or real payment credentials are required.

The Vite development server forwards same-origin /api requests to FastAPI at 127.0.0.1:8000, so backend CORS changes are not needed. Both servers must be running. For a production build check, run npm run build; npm run preview uses the same local API proxy on port 4173. This is a local preview, not an internet deployment.

## Interface

- Sign-in and registration with the existing passenger authentication.
- Book a journey using the actual station data and backend fare calculation, including standard/discounted options and payment failure simulation.
- My journeys: active/issued/completed status, fare paid, version, expiry and signed demo QR fetched from the backend.
- Change destination: obtain a quote, confirm exact version/fare, simulate settlement, refresh the new ticket/QR, and see potential refund review where applicable.
- Gate simulator: choose a ticket, select entry or exit and station, submit the current signed payload. Capture a QR for testing, switch to My journeys and modify the destination, then return to the gate simulator and test the captured older version. Clearing the capture checkbox submits the current version. Captured payloads and access tokens are held in memory only.
- Journey activity: modification history and gate-event history. Gate history is limited to the latest 100 passenger events; ticket list is limited to the latest 100 tickets.
- Responsive layout, keyboard focus styles and clear status feedback.

## First end-to-end test

1. Book Airport to Guindy (discounted, ₹24).
2. Open virtual gate simulator, select Airport entry, simulate entry. Capture current QR version 1.
3. Go to My journeys, select the entered ticket, choose Central Metro as the destination, calculate new fare (₹32), and confirm the ₹8 additional simulated payment.
4. Open simulator, select Central Metro exit. With captured version 1 selected, expect SUPERSEDED TICKET. Uncheck Use captured QR v1 and simulate exit using the current version 2. Expect completed.
5. Review activity and ticket history.

Use actual station selection; fares and states come from your backend. If an old ticket has exceeded its time limit, create a new one. Access tokens expire after 30 minutes; refreshing the browser also requires signing in again.

## Validation

- npm run build succeeded (Vite production compilation).
- npm test: eight local API client/state-formatting tests passed.
- Browser test against a mock API using the real station/fare dataset: login, booking, QR display, simulated entry, destination quote/confirmation, stale QR rejection, fresh QR exit, mobile viewport and logout passed. Desktop and mobile screenshots inspected; no horizontal overflow at 390px.
- The mock-browser test did not access the user's PostgreSQL or FastAPI instance. Live integration must be verified on the user's laptop.

## Deliberate choices and limitations

The UI uses React with lightweight custom CSS rather than additional styling dependencies. The portal is a local passenger-facing prototype; no operator-admin role, real payment gateway, production gate, live train positioning, actual refund processing, official CMRL ticketing connection or public deployment is included. Do not use a demo QR at real gates. Keep backend and frontend bound to localhost. The auth token and captured QR are intentionally not persisted in localStorage. Do not share live test tokens or QR payloads in screenshots.
