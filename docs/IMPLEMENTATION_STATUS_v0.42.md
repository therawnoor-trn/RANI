# RANI v0.42 — integration health and recovery

## Implemented

- Added a durable `worker_heartbeats` table and Alembic migration `0013_worker_heartbeats`.
- The webhook worker records an instance-scoped heartbeat each polling cycle. Multiple worker instances can report independently.
- Added `GET /v1/connections/health?workspace_id=...`, which reports workspace-scoped connected-account status, locally detectable Gmail token expiry/near-expiry, webhook queue counts, worker heartbeat age, and bounded dead-letter metadata.
- Health responses never return credential material or raw inbound webhook payloads. Provider credentials are not actively probed; non-Gmail providers are reported using locally stored connection state because reliable remote health checks require provider-specific calls and rate-limit handling.
- Added owner/admin-only `POST /v1/connections/webhook-queue/{event_id}/requeue?workspace_id=...`. It only accepts dead-letter events in the same workspace, resets bounded retry state, and records an audit event. It does not expose or rewrite the original event payload.
- Added same-origin Next.js server proxies for health and requeue operations. The mutation proxy rejects missing/foreign Origin headers and keeps API credentials server-side.
- Added an Integration Health panel to Connections with account status, queue counts, worker heartbeat status and dead-letter requeue controls.

## Verification

- `python -m pytest -q apps/api/tests apps/web/tests`: **108 passed**.
- `python -m compileall -q apps/api/app`: passed.
- `python -m py_compile` for changed API, worker, model and migration modules: passed.
- Alembic SQLite migration test: `upgrade head`, `downgrade 0012_notifications`, then `upgrade head`: passed.
- ZIP integrity and release contents are verified in the v0.42 release process.

## Limitations

- Worker health is heartbeat-based. It indicates that a worker process has checked in recently; it does not prove that every provider webhook is flowing correctly.
- Gmail token expiry is checked from the locally stored expiry timestamp. The health endpoint does not attempt refresh or external network probes.
- Telegram, WhatsApp and Meta connection status reflects local credential/connection state, not a live provider authentication probe.
- Requeued events may fail again; they return to the normal bounded retry/dead-letter policy. Requeue is restricted to owners/admins and is audit logged.
- The web app production build/TypeScript compilation remains unverified because `apps/web/node_modules` is absent in this environment. Docker runtime, deployed worker behavior, and live provider operations have not been tested.
