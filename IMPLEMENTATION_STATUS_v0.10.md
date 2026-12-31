# RANI implementation status — v0.10

**Status:** Added a server-side, read-only frontend-to-backend workspace summary bridge. This is a development integration step, not a production-ready connected workspace.

## Implemented

- Next.js server route `GET /api/rani/summary` proxies only three read-only API resources: connected accounts, unified conversations and approvals.
- API key, actor ID and workspace ID are read only from server-side environment variables; no credentials are exposed through `NEXT_PUBLIC_*` variables or sent to browser code.
- The route returns explicit `preview`, `live`, or `unavailable` mode. It does not silently turn API failures into live data.
- The workspace overview fetches the summary and displays real API counts when all three backend resources respond successfully.
- Inbox and approval detail panels remain sample UI and are explicitly labelled as sample UI even when the summary API is connected. No live message sending or approval decision is exposed in this step.
- Added `apps/web/.env.example` with the required server-side settings.

## Verification

- Restored v0.9 source from the user's Library and verified its ZIP integrity.
- Backend regression suite rerun after this change: **25 passed**.
- Backend Python compile check: passed.
- New frontend route and client integration were reviewed against the existing FastAPI route contracts.
- Frontend TypeScript/Next.js build was **not verified**: npm dependency installation timed out in this environment and `node_modules` was not available.

## Still outstanding

- Full inbox list and message-detail rendering from real API data.
- Real approval queue rendering and safe review/decision interactions.
- Secure production authentication; current backend identity headers are development-only.
- PostgreSQL concurrency and provider-send reconciliation.
- Instagram and Facebook official integrations.
- Provider credentials, HTTPS callbacks, live account tests, deployment and monitoring.

## Local development configuration

Copy `apps/web/.env.example` to `apps/web/.env.local` and set the four values. Keep all values server-side. The backend must be running and reachable from the Next.js server. Do not expose the development API key or publish this setup as a production deployment.
