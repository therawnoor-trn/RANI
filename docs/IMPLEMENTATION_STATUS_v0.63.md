# RANI implementation status — v0.63

## Changes

- Extracted the webhook queue lease operation into `claim_pending_events`, a small transaction boundary that can be exercised independently from event normalization.
- The helper clamps claim batches to 1–500, uses `FOR UPDATE SKIP LOCKED`, marks the complete selected batch as `processing`, assigns lease timestamps and increments attempts before committing once.
- Added unit coverage for bounded claims, persisted lease state and subsequent claims.
- Added an opt-in PostgreSQL concurrency test using two independent SQLAlchemy sessions/threads. It verifies that two workers claim disjoint batches and collectively claim the full fixture set.
- The PostgreSQL test is enabled only when `RANI_TEST_POSTGRES_URL` points to a dedicated, migrated test database. It creates and cleans up only uniquely named fixture records; it does not drop schema objects.

## Verification

- Full API + web test suite: **169 passed, 1 skipped**. The skipped test is the opt-in PostgreSQL concurrency test because `RANI_TEST_POSTGRES_URL` is not configured in this environment.
- Python compilation: passed.
- Alembic migration head: `0013_worker_heartbeats` (unchanged; no schema change).

## Remaining release blockers

- Real PostgreSQL concurrency test still needs to be run against a dedicated PostgreSQL test database; SQLite results are not a substitute.
- Frontend npm lockfile and reproducible production build remain incomplete.
- Docker Compose and real PostgreSQL/Redis service-stack runtime tests have not been run in this environment.
- Live OIDC and provider integrations have not been validated against production accounts.

This increment makes the queue-claim boundary directly testable and adds a real PostgreSQL concurrency test harness. It does not claim that PostgreSQL concurrency has already passed or that RANI is production-live.
