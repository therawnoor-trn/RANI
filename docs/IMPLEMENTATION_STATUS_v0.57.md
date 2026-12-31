# RANI v0.57 — strict frontend lockfile consistency checks

## Changes
- Strengthened `scripts/release_preflight.py` to validate JSON object shapes for the frontend manifest and lockfile.
- Requires npm lockfile v2+ root package metadata and checks that `dependencies`, `devDependencies`, and `optionalDependencies` exactly match `apps/web/package.json`.
- Rejects malformed package sections and malformed lockfile `packages` metadata with actionable, fail-closed messages.
- Added regression coverage for dependency drift, missing root metadata, malformed manifest/lockfile shapes, and valid lockfile metadata.

## Verification
- Full API + web regression suite: **157 passed**.
- Python compilation: **passed**.
- Alembic migration graph: **0013_worker_heartbeats** (single head).
- Release preflight: **blocked as expected** because `apps/web/package-lock.json` is still missing and Docker is unavailable. Node and npm are present.
- No frontend production build, Docker/PostgreSQL/Redis runtime, live OIDC, or live provider tests were performed.

## Remaining release blockers
1. Generate and commit the real npm lockfile in a network-enabled environment; run `npm ci`, TypeScript checks, and a clean Next.js production build.
2. Run the Compose stack with PostgreSQL and Redis; verify migrations, row locking, worker concurrency, restart/recovery, and health checks.
3. Validate OIDC and provider integrations with approved test accounts.
4. Complete production deployment, HTTPS, secret rotation, backup/restore, and monitoring checks.

This increment improves detection of lockfile drift; it does not make RANI production-ready.
