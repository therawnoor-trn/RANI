# RANI implementation status — v0.41

## Workspace notification centre

- Added migration `0012_notifications` with per-recipient notifications and per-workspace/per-user notification preferences.
- Notifications are fanned out to current workspace members and have independent read state per recipient.
- Dedupe key uniqueness is enforced per recipient, preventing repeated webhook/approval processing from creating duplicate visible alerts.
- Added authenticated endpoints:
  - `GET /v1/notifications?workspace_id=...&unread_only=false&limit=50`
  - `POST /v1/notifications/{notification_id}/read?workspace_id=...`
  - `POST /v1/notifications/read-all?workspace_id=...`
  - `GET /v1/notifications/preferences?workspace_id=...`
  - `PUT /v1/notifications/preferences?workspace_id=...`
- Preference categories: approvals, delivery, webhooks, and connections; each category and the global notification switch can be controlled per user and workspace.
- Approval requests, approval decisions, successful sends, failed/uncertain sends, dead-letter webhook events, and account disconnects now generate in-app notifications.
- Notifications expose bounded, sanitized title/body/metadata and target references; raw webhook payloads and provider credentials are not included.
- Added same-origin Next.js server routes for listing, marking one/all read, and getting/updating preferences.
- Added Notifications navigation, unread count, notification history, mark-read actions, and category preference controls to the web app.

## Verification

- `python -m pytest -q apps/api/tests apps/web/tests`: **101 passed**.
- `python -m compileall -q apps/api/app`: passed.
- `python -m py_compile` on notification, approval, connection and webhook modules: passed.
- Fresh SQLite Alembic upgrade through `0012_notifications`: passed.
- Alembic downgrade from `0012_notifications` to `0011_durable_webhook_queue`: passed.
- ZIP integrity: verified.

## Limitations / operational notes

- Notification generation is in-app only; push, email, SMS and mobile OS notifications are not implemented.
- Reconnect/credential-expiry monitoring is not yet a scheduled health monitor. Explicit account disconnects generate alerts; proactive provider-health checks remain future work.
- Notification preferences are available in the UI and API, but do not yet govern external push channels because those channels do not exist.
- Frontend production build and TypeScript validation remain unverified: the web dependency tree (`next`, `react`, and type packages) is not installed. `tsc` was attempted and could not complete because those dependencies/types are missing; this is an environment limitation, not a successful typecheck.
- Docker runtime, production database concurrency, live provider delivery and live webhook execution were not tested.
