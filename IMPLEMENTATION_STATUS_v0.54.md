# RANI v0.54 — sign-in handoff and session hardening

## Changes
- Bound session-token input before hashing or database lookup: empty, non-ASCII, and over-512-character values are rejected; revocation follows the same guard.
- Added OIDC subject, verified-email, and issuer length/shape checks before identity persistence.
- Replaced the OIDC callback's broad `unsafe-inline` script policy with a SHA-256 CSP hash for the single fixed auto-submit script.
- Reworked the browser OIDC handoff to accept only URL-encoded form data and consume the request body as a bounded stream (8 KiB maximum) before extracting the one-time session token.
- Added regression tests for the new session, OIDC claim, CSP, and bounded-handoff behavior.

## Verification
- Full API + web test suite: **148 passed**.
- Python compilation: passed.
- Alembic graph: 13 revisions, one head (`0013_worker_heartbeats`); `alembic heads` and `alembic history` passed.
- No Docker, Podman, PostgreSQL server, `initdb`, or `pg_ctl` executable is available in this environment. PostgreSQL runtime migration and Compose startup remain unverified.
- Frontend dependencies are not installed and no package lockfile is present; a Next.js production build and TypeScript compilation were not run.
- OIDC/provider integration tests use controlled test doubles; no live identity provider or messaging-provider test was performed.

## Remaining launch blockers
- Add and validate a committed frontend lockfile, then run a clean production build.
- Validate migrations and transaction/concurrency behavior against a real disposable PostgreSQL instance.
- Run the Compose stack and verify worker restart/recovery behavior.
- Configure a real OIDC provider and perform end-to-end login, logout, cookie, and revocation tests.
- Complete live provider webhook and outbound delivery tests with approved test accounts, plus deployment/operations readiness checks.
