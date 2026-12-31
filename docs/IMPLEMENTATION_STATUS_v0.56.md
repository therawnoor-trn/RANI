# RANI v0.56 — release reproducibility preflight

## Changes
- Added `scripts/release_preflight.py`, a fail-closed preflight that checks for a committed npm lockfile, verifies its manifest identity and lockfile format, and detects required Node/npm/Docker tooling.
- Added regression tests for missing, mismatched and valid lockfile metadata.
- The preflight reports blockers as structured JSON and exits non-zero when release prerequisites are missing.

## Verification
- Full API + web regression suite: **152 passed** (149 existing + 3 new preflight tests).
- Python compilation: **passed**.
- Alembic migration head: **0013_worker_heartbeats** (single head).
- Frontend lockfile: **still missing**. Attempted npm lockfile generation, but the npm registry was unreachable from the build environment; offline generation also failed because required package metadata was not cached.
- Docker/PostgreSQL runtime: **not run**; Docker, PostgreSQL and Redis executables are unavailable in this environment.
- No live OIDC/provider tests were performed.

## Remaining blockers
1. Generate and commit `apps/web/package-lock.json` in a network-enabled environment, then run `npm ci`, TypeScript checks and a clean Next.js production build.
2. Run the Compose stack against PostgreSQL/Redis and verify migrations, row locking, worker concurrency, restart/recovery and health checks.
3. Run configured OIDC and provider integration tests with approved test accounts.
4. Complete production deployment, HTTPS, secret rotation, backup/restore and monitoring checks.

This version does not claim production readiness or successful frontend/PostgreSQL runtime validation.
