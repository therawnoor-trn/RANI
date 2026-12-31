# RANI v0.15 — Approval inspection experience

## Implemented
- Reworked the live approval queue into a selectable request list and detail panel.
- Shows the exact recorded action payload as individual fields.
- Displays provider, action, status, request identifier, expiry, requester, approver, execution timestamp, and failure code where available.
- Displays the SHA-256 payload integrity hash returned by the API.
- Adds explicit read-only messaging and keeps decision/execution controls unavailable until real authentication and role verification are connected.
- Adds responsive layout styling for desktop and mobile.

## Verification
- Backend regression suite: 39 passed.
- Python compile and migration chain are unchanged from v0.14; this milestone changes the web UI only.
- ZIP integrity check passed.
- Frontend production build remains unverified: `npm install --no-audit --no-fund` timed out in this environment, so Next.js dependencies were not available for a build.
- No provider send or live deployment was performed.
