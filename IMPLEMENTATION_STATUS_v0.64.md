# RANI implementation status — v0.64

## Changes

- Added two PostgreSQL partial indexes for durable webhook queue claims:
  - pending events: `(workspace_id, available_at, received_at)` where status is `pending`;
  - stale processing leases: `(workspace_id, locked_at, received_at)` where status is `processing`.
- Mirrored the index definitions in SQLAlchemy metadata for test schema creation and added regression coverage that both indexes are present.
- Added Alembic migration `0014_webhook_claim_indexes`; downgrade removes both indexes. No existing data is rewritten.

## Verification

- Full API + web test suite: **170 passed, 1 skipped**. The skipped test is the opt-in PostgreSQL two-worker concurrency test because `RANI_TEST_POSTGRES_URL` is not configured in this environment.
- Python compilation: passed.
- Alembic heads: exactly one, `0014_webhook_claim_indexes`.
- The partial-index metadata test passed against SQLite. This verifies model registration only; it does not substitute for PostgreSQL query-plan or concurrency testing.

## Remaining release blockers

- Run migration `0014` and the two-worker concurrency test against a dedicated PostgreSQL database.
- Frontend npm lockfile and reproducible production build remain incomplete.
- Docker Compose and real PostgreSQL/Redis service-stack runtime tests have not been run in this environment.
- Live OIDC and provider integrations have not been validated against production accounts.

This increment improves queue-claim lookup efficiency for pending and stale events. It does not claim that real PostgreSQL concurrency has passed or that RANI is production-live.
