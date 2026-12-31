# RANI implementation status — v0.60

## Changes

- The webhook worker now discovers both due `pending` events and `processing` events whose five-minute lease has expired. Previously, the event processor could reclaim stale leases, but the worker's workspace discovery query only selected pending events; a process restart could therefore strand stale events indefinitely.
- Webhook retry records now store only the exception class name in `inbound_events.last_error`. Exception messages are not persisted because they can contain provider response fragments, identifiers, or other sensitive details. Worker heartbeat telemetry continues to store only exception type names.
- Added regression coverage for stale-lease discovery and safe retry-error persistence.

## Verification

- Full API + web test suite: **166 passed**.
- Python compilation: passed.
- Alembic migration head: unchanged; no schema change in this increment.

## Remaining release blockers

- The frontend npm lockfile is still missing; a reproducible `npm ci` and production build have not been completed.
- Docker Compose and real PostgreSQL/Redis runtime tests have not been run in this environment.
- Live OIDC and provider integrations have not been validated against production accounts.

This increment improves recovery correctness and error-data minimization. It does not make RANI production-live or deployment-ready.
