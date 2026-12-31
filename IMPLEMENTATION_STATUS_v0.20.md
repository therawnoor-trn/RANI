# RANI implementation status — v0.20

## Delivered in this milestone

- Added Next.js server-side proxy routes for Personal Agent profile list/create, update, and delete operations.
- Connected the Personal Agent screen to those routes.
- The screen loads saved relationship profiles from the API, allows selecting an existing profile or creating a new one, and supports secure save/update/delete operations.
- Profile content continues to be encrypted by the FastAPI backend before storage; the browser does not receive the backend API key.
- The UI reports paid-plan entitlement lock separately from API unavailability and keeps local preview persistence only when backend storage is unavailable.
- Draft-only remains the only supported autonomy mode. No connector read, reply generation, or message send behaviour was added.

## Verification

- Backend regression suite: **45 passed**.
- Python compilation: passed.
- Frontend dependency installation: attempted with `npm install --no-audit --no-fund --prefer-offline`, but timed out.
- Frontend production build: **not verified** because dependencies could not be installed in this environment.
- Global TypeScript invocation was attempted but cannot provide a valid project typecheck without the missing Next.js/React/type packages; resulting missing-module/type errors are environment-related and are not counted as a successful check.

## Important limitations

- The Next.js bridge currently follows the existing server configuration pattern (`RANI_API_KEY`, `RANI_ACTOR_ID`, and `RANI_WORKSPACE_ID`). `RANI_ACTOR_ID` is only accepted by the API when development actor-header authentication is enabled. This is not a production multi-user authentication solution.
- Production OIDC/session login and per-user session propagation to the web app remain outstanding.
- The Personal Agent paid entitlement is enforced by the backend, but subscription purchase, billing provider integration, and signed billing webhooks are not implemented.
- No live provider credentials, public deployment, or real message traffic were tested.
- The Personal Agent remains a secure profile store and planning interface, not an active message agent.

## Next engineering priorities

1. Complete production login/session handling and replace static actor identity in the web bridge with the authenticated user's session.
2. Add provider-neutral entitlement lifecycle and verified billing webhooks before enabling paid access.
3. Restore frontend dependency installation/build verification and run browser-level UI tests.
4. Continue official Gmail and Telegram live integration work, followed by Meta's official WhatsApp Business, Instagram Professional, and Facebook Page/Messenger APIs.
