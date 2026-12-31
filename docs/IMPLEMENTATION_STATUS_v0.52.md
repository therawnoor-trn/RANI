# RANI v0.52 — production database credential guard

## Changes
- Production PostgreSQL URLs are parsed and validated rather than accepted based only on their scheme.
- Production requires a database host, database name, dedicated username, and password.
- Known development/default passwords and passwords shorter than 24 characters are rejected.
- Added regression cases for the default Compose password, short passwords, and incomplete PostgreSQL URLs.

## Verification
- Full API + web test suite: **137 passed**.
- Python compilation: passed.
- Alembic migration graph: 13 revisions, one head (`0013_worker_heartbeats`).
- `alembic heads` and `alembic history`: passed.
- No Docker executable is available in this environment; container startup, PostgreSQL runtime migration, Redis behavior, and deployment remain unverified.
- Frontend production build remains unverified; npm dependencies are not installed in the working tree.
- No live OIDC or provider-account tests were performed.

## Remaining launch blockers
- Run migrations against a real disposable PostgreSQL instance and validate concurrency/locking behavior.
- Build and run the complete Compose stack in a Docker-capable environment.
- Install frontend dependencies and run the production Next.js build.
- Configure a real OIDC provider and validate login/logout/session revocation.
- Perform live provider webhook and outbound delivery tests with approved test accounts.
- Complete external HTTPS ingress, secrets management, backups/restore, monitoring and incident-response checks.
