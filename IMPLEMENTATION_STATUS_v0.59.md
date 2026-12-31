# RANI v0.59 — webhook worker readiness probe

## Changes
- Added `GET /ready/worker` for container/orchestrator readiness checks on the durable webhook worker.
- The probe requires a persisted `webhook-worker` heartbeat within `RANI_WORKER_HEARTBEAT_MAX_AGE_SECONDS` (default 30 seconds; minimum 5 seconds).
- A failed last cycle, missing heartbeat, or stale heartbeat returns a structured HTTP 503.
- Database failures are sanitized to a generic dependency response; driver and connection details are not exposed.
- Existing `/health` process liveness and `/ready` API/database readiness semantics are unchanged.
- Added regression coverage for healthy, missing, stale, failed-cycle, and database-error cases.

## Verification
- Full API + web regression suite: **165 passed**.
- Python compilation and Alembic head check are recorded in the release verification below.
- Worker readiness uses deterministic database doubles; no live PostgreSQL or multi-container worker runtime was available.

## Deployment note
Configure the webhook-worker container's readiness probe to call `/ready/worker` on the API service. Keep the API liveness probe on `/health` and API readiness on `/ready`. The worker probe is an operational signal, not a replacement for queue-depth monitoring or alerting.

## Remaining release blockers
1. Generate and commit the real npm lockfile in a network-enabled environment; run `npm ci`, TypeScript checks, and a clean Next.js production build.
2. Run the Compose stack with PostgreSQL and Redis; verify migrations, row locking, worker concurrency, restart/recovery, and health checks.
3. Validate OIDC and provider integrations with approved test accounts.
4. Complete production deployment, HTTPS, secret rotation, backup/restore, and monitoring checks.

This increment adds a worker readiness probe; it does not make RANI production-ready.
