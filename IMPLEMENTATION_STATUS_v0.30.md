# RANI implementation status — v0.30

## Focus: real workspace activity timeline

### Changes
- Added `GET /v1/connections/activity` with workspace-membership enforcement and a bounded 1–200 event limit.
- The endpoint returns audit metadata only: event type, target reference, safe structured details and timestamp. It does not return provider credentials, raw webhook payloads, or message bodies.
- Added a server-side Next.js activity proxy. API keys and session credentials remain server-side; the browser receives only the current workspace's event list.
- Replaced the Activity page's hard-coded engineering/sample entries with live audit events.
- Preview, loading, unavailable and empty states are explicit. Preview mode no longer presents invented sample activity as real workspace history.
- Existing audit-producing workflows now surface in the Activity page: connection creation/refresh/disconnect, message drafts/sends, and approval request/decision/execution/ambiguous outcomes.

### Verification
- `python -m pytest -q apps/api/tests apps/web/tests`: **69 passed**.
- `python -m compileall -q apps/api/app`: passed.
- ZIP integrity: passed.
- Frontend production build and Docker build remain unverified because npm registry access is unavailable in this environment.

### Limitations
- This timeline displays events already written to `audit_events`; it does not yet provide a full event stream for every read, login, sync, webhook or background task.
- No deployment or live provider activity is claimed.
- Production OIDC provider configuration and real Gmail/Telegram/Meta credentials remain outstanding.
