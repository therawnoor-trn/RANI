# RANI v0.55 — strict OIDC browser handoff parsing

## Changes
- The browser OIDC handoff now requires exactly one form field, `session_token`; duplicate token fields and unexpected fields are rejected.
- UTF-8 decoding is fatal rather than silently replacing malformed byte sequences.
- Added a regression test for duplicate/unexpected form fields and invalid UTF-8 handling.

## Verification
- Full API + web regression suite: **149 passed**.
- Python compilation: passed.
- Alembic heads: one head, `0013_worker_heartbeats`.
- ZIP archive integrity: passed.
- Frontend production build and TypeScript compilation remain unverified because dependencies are not installed and no lockfile is present.
- No Docker/Podman/PostgreSQL runtime or live OIDC/provider test was performed.

## Remaining launch blockers
- Commit a frontend dependency lockfile and run a clean production build/type check.
- Validate migrations, row locking and worker concurrency against real PostgreSQL/Redis.
- Run the complete Compose stack and test restart/recovery behaviour.
- Validate login, logout, cookie security and revocation against a configured real OIDC provider.
- Complete live provider webhook and outbound delivery tests with approved test accounts.
- Complete HTTPS deployment, secret rotation, backup/restore, monitoring and incident-response checks.
