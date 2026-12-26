# MetroFlex — Phase 21: Mobile Responsiveness and Progressive Web App

This is an **incremental frontend-only update for Phase 18**. Phases 19
and 20 are intentionally skipped. All existing backend routes, authentication,
security event logs, fare rules, no-refund rules, signed QR validation,
Razorpay Test Mode and PostgreSQL data remain in place.

## 1. Install the update (Windows)

1. Stop the running frontend (Ctrl+C). If you stop the backend too, restart
   it in step 2. Back up the project before replacing any files.
2. Extract this ZIP directly into your existing `F:\MetroFlex` folder.
   Preserve the folder structure. Replace these seven existing frontend
   files, or merge your own changes if you customized them after Phase 18:
   - `frontend/index.html`
   - `frontend/vite.config.js`
   - `frontend/src/main.jsx`
   - `frontend/src/AdminApp.jsx`
   - `frontend/src/NetworkPlanner.jsx`
   - `frontend/src/QRScanner.jsx`
   - `frontend/src/api.js`

   The remaining files in this update are new. The ZIP does not include
   your backend, .env, database, existing package lock/node_modules,
   or your personal data. No new dependencies, migrations or database
   reset are needed if Phase 18 was already working.

## 2. Start the backend (if it is not already running)

Open PowerShell:

```powershell
cd F:\MetroFlex\backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn main:app --reload --no-proxy-headers
```

This is the same local Phase 18 server at http://127.0.0.1:8000.

## 3. Build and start the PWA

**Use the production build preview rather than the development server
when testing installation or offline behavior.**

In a separate PowerShell terminal:

```powershell
cd F:\MetroFlex\frontend
npm run build
npm run preview
```

Open **http://127.0.0.1:4173/** in Microsoft Edge or Chrome.
The preview server proxies the existing /api paths to FastAPI on port 8000.
The admin portal is **http://127.0.0.1:4173/admin**.

The production build automatically generates `dist/sw.js` along with
hashed JavaScript and CSS files. Do not hand-edit dist or sw.js; rebuild
from source after changes. The existing `npm run dev` workflow on port 5173
still works for development and responsive styling, but Phase 21 does not
register a service worker in dev mode. Keep the preview terminal running
while testing the installed app. An installed browser app does not start
FastAPI or Vite by itself.

## 4. Install MetroFlex on your computer or mobile device

- **Edge / Chrome desktop:** when the browser provides an install prompt,
  click **Install app** in the MetroFlex top bar, then confirm the native
  browser dialog. If the toolbar instead says **Installation help**, use
  the browser's address-bar install option or its menu (e.g. Apps /
  Install this site as an app), if available. Installed MetroFlex opens
  in a standalone window with its own app icon.
- **Android:** on a supported, HTTPS-hosted copy, open the browser menu
  and select Install app / Add to Home screen.
- **iPhone / iPad:** on a supported, HTTPS-hosted copy, use Safari's
  Share menu → Add to Home Screen.

Menus vary by browser/version and are not guaranteed to be identical.
localhost / 127.0.0.1 is the local secure-context exception on the device
running the server. A phone cannot use the PC's 127.0.0.1 address; its
own loopback points to itself. A plain HTTP LAN IP is not a reliable
PWA/secure camera origin. Mobile installation on a real phone requires
an appropriately secured accessible origin (HTTPS), which can be handled
in the future cloud deployment phase. Do not expose the local development
server or database publicly.

## 5. What is new

- Responsive five-item passenger bottom navigation: Book, Routes, Journeys,
  Gate and More. The More menu opens Payments and Notifications & receipts;
  unread notifications appear on it. Desktop retains the existing sidebar.
- Improved touch controls, smaller-screen forms, safe-area spacing, mobile
  maps, ticket cards and horizontally scrollable admin records.
- Web app manifest, MetroFlex PNG app icons (including a maskable icon and
  an Apple touch icon), standalone display mode, install prompt support
  and installation instructions.
- Build-versioned service worker that precaches an explicit allowlist of
  public static assets: generated hashed JS/CSS, icons, manifest and a
  generic offline page. It handles no API requests, authenticated
  responses or third-party payment-provider scripts.
- On a detected network disconnect, the currently open page hides passenger
  and administrator details, prevents interaction and stops the QR
  scanner camera. It shows a connection-required screen. Reconnect and
  select **Reconnect to MetroFlex** to verify the public API before
  continuing. Live journey and payment information is refreshed.
- If you reopen an already prepared app while the network or frontend
  server is unavailable, the public offline screen is shown instead of
  a stale authenticated session.
- Browser updates wait until old app windows/tabs close. If an update is
  ready, finish or reconcile any checkout, close all MetroFlex tabs/app
  windows on that origin, then reopen. No automatic reload during payment.

## 6. Safety and privacy

This student prototype deliberately **does not support offline ticket
booking, modifications, payment confirmation, login or gate approval**.
No API responses, passenger profile, QR payload, fare receipt, password,
admin security record, bearer token, payment proof or provider secret is
put into Cache Storage or local/session storage by this phase. Manually
downloaded QR or PDF files are normal user-controlled downloads; they do
not acquire offline validity. The connection overlay hides the current
in-memory page rather than persisting it. Reloading or closing the app
still requires signing in again.

The API client refuses calls when the browser explicitly reports offline
and continues to use no-store requests when online. Network status is
only the browser's connectivity indication, not proof the backend is up.
If FastAPI is unavailable while the browser reports online, ordinary API
errors remain visible. The server still decides ticket validity and
enforces Phase 18 rules.

There is no background sync or automatic replay of payment, booking,
modification or gate operations. Revalidation after reconnect refreshes
the authenticated view. A booking's in-memory idempotency reference is
kept while the same view remains mounted; restarting/navigating away
does not persist that reference. If a payment or booking response is
interrupted, review My journeys and Payments before manually attempting
again. Real payment settlement, production deployment and native Android/
iOS packaging are not included.

## 7. Quick smoke test

1. Visit http://127.0.0.1:4173 and sign in. Check the installation action
   or help in the top bar.
2. Press F12 in Edge/Chrome and use the device emulation toolbar
   (Ctrl+Shift+M). Select a phone-size viewport. Try Book, Routes,
   Journeys, Gate and More → Payments / Notifications & receipts. Verify
   existing ticket and no-refund rules continue to behave as before.
3. In DevTools → Application, inspect Manifest, Service Workers and
   Cache Storage. The active MetroFlex cache should contain only the
   public asset allowlist. No /api records should appear. Wait until the
   worker is activated before testing offline refresh.
4. With a demo session open, temporarily simulate offline connectivity.
   The private page should be hidden. Restore online and select Reconnect
   to MetroFlex. The server must be reachable before live details refresh.
   Reload while offline only after the service worker is active: the
   generic offline page should appear instead of the signed-in screen.
5. Open /admin. Check the existing Security monitoring and Activity
   records views.

If testing offline in DevTools, remember to restore No throttling /
Online before returning to normal operation. If the worker is stuck in
waiting, finish pending payments, close all windows on that local origin,
and reopen. In a disposable test browser profile only, use DevTools
Application → Service Workers to unregister the worker and Cache Storage
to clear only MetroFlex public cache entries, then reload online to
reinstall. Do not clear unrelated browser data.

## 8. Verification performed

- **45 frontend tests passed** (35 prior regression tests and 10 Phase 21
  checks, including allowlist, manifest/icon, response MIME type, worker
  install/activate/failure, network-only API/mutations and offline client).
- Vite production build succeeded and generated a versioned service worker.
- Chromium browser tests used actual production preview requests to the
  Phase 18 FastAPI routers backed by a disposable PostgreSQL database.
  The manifest was parsed; worker activation and exact public cache contents
  were verified; the installation help and synthetic prompt interaction
  were tested. A native OS installation or physical phone install was not
  performed.
- All six mobile passenger views, narrow 320px and 390px viewports,
  desktop booking and Phase 18 mobile administrator console were checked.
- A booking response was deliberately lost **after the database committed
  it**. Network disconnect and reconnect were simulated. Manual retry
  used the same in-memory booking reference and did not create a second
  ticket. An authenticated entry scan still worked. Offline navigation
  displayed only the public offline screen, and the browser's Cache
  Storage remained unchanged after authenticated use.
- Testing used the recovered Phase 18 application sources and an isolated
  compatible station/fare dataset. It did not access your Windows
  installation, your Razorpay account, real payments or real metro gates.
