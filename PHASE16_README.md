# MetroFlex — Phase 16: Interactive Metro Network Map and Journey Planner

This incremental update is for a working Phase 15 installation. It adds
route planning to the existing React passenger portal and two read-only
FastAPI endpoints. It does not change PostgreSQL tables or records, payment
configuration, QR signing, modification rules, virtual gate policy, or the
Phase 15 admin dashboard.

## Install on Windows

1. Stop FastAPI and Vite with Ctrl+C.
2. Back up your MetroFlex project, particularly frontend/src/main.jsx and
   backend/main.py. If you customized main.jsx after Phase 15, merge the
   Phase 16 changes rather than overwriting your custom work.
3. Extract MetroFlex_Phase16.zip directly into F:\MetroFlex, keeping the
   backend and frontend folder structure. Allow replacement of the existing
   frontend/src/main.jsx. All other included application files are new.
4. Open F:\MetroFlex\backend\main.py. Add these two lines exactly once
   after the existing FastAPI application and router registrations:

```python
from network_api import router as network_router
app.include_router(network_router)
```

Keep the previous routers, including the admin router. No new Python or npm
dependencies, database migrations, database resets or seed operations are
required if your earlier phases work.

## Run it

Backend terminal (PowerShell):
```powershell
cd F:\MetroFlex\backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn main:app --reload
```

Frontend terminal:
```powershell
cd F:\MetroFlex\frontend
npm run dev
```

Open http://127.0.0.1:5173/ (use the actual port printed by Vite if different).
Sign in as a passenger, not an administrator. The admin portal remains at
http://127.0.0.1:5173/admin.

## What to try

- Select **Network & routes** in the passenger navigation.
- Default route: Airport to Central when both are active.
- Choose a boarding station and destination using the lists, or use the
  searchable schematic map. Click a station dot (keyboard Enter/Space works),
  then use the station inspector to choose boarding or destination.
- Use **Swap route stations**, **Digital fare / Standard fare**, and map zoom
  controls. Fit shows the whole schematic; zoom and scroll for readable labels.
- Plan Airport to Poonamallee Bypass to see the three modeled corridors and
  transfers at Alandur and Vadapalani.
- Review the ordered line legs, number of stops and transfers, quoted fare
  and expandable full station list.
- **Use this route for booking** fills the existing booking form with the
  chosen source, destination and fare type. The existing backend re-quotes
  and processes the demo payment only after the passenger confirms booking.
- In **My journeys**, select an issued/entered or historical ticket and choose
  **View booked route**. This opens the route for the ticket's latest stored
  destination and fare type, including after a destination modification.
  The map is a planning preview, not a live passenger position or a historical
  record of the exact route actually traveled. Changing the planner's inputs
  never changes an existing ticket. Use the existing Change destination flow
  for a genuine modification.
- In **Book journey**, **Preview route on network** previews current booking
  form selections without creating an order or charging a payment.
- Existing early-exit/no-refund/beyond-destination rules remain authoritative
  in the virtual gates. The planner uses the same deterministic minimum-stop
  route as those rules. It does not grant extra exit privileges.

## Test Swagger endpoints

Open http://127.0.0.1:8000/docs and find **Network and journey planner**.

- GET /network — real PostgreSQL station IDs, names, active status and
  corridor membership from the existing route_rules.CORRIDORS.
- GET /network/plan — source_id, destination_id, fare_type (discounted or
  standard). Uses actual station IDs, not presumed numeric station codes.
  Returns ordered route, legs, interchange details, stop count, and INR
  fare in paise. Stop count excludes the boarding station.

For example, find Airport and Poonamallee Bypass station IDs in GET /network,
then use those IDs to plan. Compare the result to the existing GET /fares
quote and GET /gates/allowed-exits/{ticket_id} for a ticket on that journey.
A same-station request returns HTTP 400; unavailable, inactive or disconnected
routes return HTTP 404. Invalid numeric query parameters return HTTP 422.

Both network APIs are public, read-only, and expose only station topology
and fare information. They do not expose passenger or payment data.

## Scope

The diagram is an original schematic of the **existing 51-station MetroFlex
prototype**, not a geographic map or an authoritative CMRL service map.
The Yellow Phase II Porur-Poonamallee branch's modeled connection at
Vadapalani is inherited from the earlier routing implementation; it must
not be interpreted as a verified operational interchange. All station names,
IDs, availability flags and edges derive from the existing system.
Inactive or missing stations are indicated and cannot be selected.
Actual live train positions, arrival times, frequencies, service disruptions,
and real-world transfer distances are not included. No journey time is
invented or presented as a live ETA.

The code is an incremental update based on the previously delivered
Phase 6–15 files. It has not inspected or modified your local Windows
database, secrets or project files. The development PostgreSQL test used
the existing dataset with deliberately different station IDs and minimal
stand-ins for the original local models/database module.

## Run the isolated new unit tests

Backend (activated venv):
```powershell
python -m unittest test_network_rules
```

Frontend:
```powershell
npm test
npm run build
```

Verification completed: 108 backend unit/regression tests passed (including
all 2,550 distinct ordered station-pair route/leg checks); 30 frontend unit
tests passed; production Vite build succeeded. The isolated PostgreSQL test
confirmed public topology, fare quotes, inactive station handling, no writes
from planning, and exact consistency between a modified ticket route and
allowed virtual-gate exits. Chromium tests covered keyboard map selection,
station search, zoom, swap, fare changes, booking handoff through a successful
simulated booking, updated-ticket preview, mobile fit, and Phase 15 admin login.
