# RANI implementation status — v0.61

## Changes

- Added deterministic round-robin workspace selection to the webhook worker. The previous discovery query had an arbitrary 1,000-workspace cap; with a stable database return order, workspaces outside that prefix could be repeatedly deferred. The worker now stores the last visited workspace ID in its existing heartbeat metadata and rotates the next cycle's start position.
- Pending events are now considered for workspace discovery only when `available_at` is due. This avoids polling workspaces that contain only events waiting for exponential retry backoff. Expired `processing` leases remain discoverable.
- Added regression coverage for stable rotation, wraparound, missing cursor and empty input.

## Verification

- Full API + web test suite: **167 passed**.
- Python compilation: passed.
- Alembic migration head: unchanged; no schema change.

## Remaining release blockers

- Frontend npm lockfile and reproducible production build remain incomplete.
- Docker Compose and real PostgreSQL/Redis runtime tests have not been run in this environment.
- Live OIDC and provider integrations have not been validated against production accounts.

This increment improves multi-workspace queue fairness and avoids polling retry-delayed work. It does not make RANI production-live or deployment-ready.
