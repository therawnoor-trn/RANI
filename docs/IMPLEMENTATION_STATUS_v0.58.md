# RANI v0.58 — API liveness and database readiness probes

## Changes
- Kept `GET /health` as a process-level liveness check; it does not require the database to be available.
- Added `GET /ready`, which runs `SELECT 1` through the configured SQLAlchemy engine.
- Returns HTTP 200 with a database-ready check only after the probe succeeds.
- Returns a sanitized HTTP 503 when SQLAlchemy reports a database failure. Driver messages, hostnames, and connection details are not returned to callers.
- Added regression tests for healthy readiness, database failure, and liveness during database failure.

## Verification
- Full API + web regression suite: **160 passed**.
- The readiness route was tested with deterministic healthy and failing engine doubles; no real PostgreSQL service was available.
- This increment does not claim a live PostgreSQL, Redis, Docker Compose, frontend production-build, or provider integration test.

## Deployment note
Configure the API container's liveness probe to call `/health` and its readiness probe to call `/ready`. Do not use `/ready` as a liveness probe: a database outage should remove the API from traffic without causing a restart loop.

## Remaining release blockers
1. Generate and commit the real npm lockfile in a network-enabled environment; run `npm ci`, TypeScript checks, and a clean Next.js production build.
2. Run the Compose stack with PostgreSQL and Redis; verify migrations, row locking, worker concurrency, restart/recovery, and health checks.
3. Validate OIDC and provider integrations with approved test accounts.
4. Complete production deployment, HTTPS, secret rotation, backup/restore, and monitoring checks.

This increment adds deployment probes; it does not make RANI production-ready.
