# RANI implementation status — v0.62

## Changes

- Fixed a webhook-worker batch-claim race. Previously, candidate rows were selected with `FOR UPDATE SKIP LOCKED`, but each event was marked `processing` and committed individually. The first commit released locks on the remaining selected rows while they were still `pending`, allowing another worker to claim them before the original worker reached them.
- The worker now marks every selected event as `processing`, assigns its lease timestamp and increments its attempt count inside one transaction, then commits the complete claim before processing individual events.
- Processing re-fetches each claimed event by ID and skips it if it no longer exists or is no longer in the claimed state.
- Added a regression test that verifies the complete batch is in `processing` state before the first event is normalized.

## Verification

- Full API + web test suite: **168 passed**.
- Python compilation: passed.
- Alembic migration head: `0013_worker_heartbeats` (unchanged; no schema change).
- SQLite-backed regression tests passed. This does not replace a real PostgreSQL multi-worker concurrency test.

## Remaining release blockers

- Frontend npm lockfile and reproducible production build remain incomplete.
- Docker Compose and real PostgreSQL/Redis runtime tests have not been run in this environment.
- Live OIDC and provider integrations have not been validated against production accounts.

This increment closes a concrete batch-claim race in the worker implementation. It does not make RANI production-live or deployment-ready.
