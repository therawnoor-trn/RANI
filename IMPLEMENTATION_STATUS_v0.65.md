# RANI implementation status — v0.65

## Delivered

- Added nullable `inbound_events.lease_token` and Alembic migration `0015_webhook_lease_tokens`.
- Each queue claim receives a fresh UUID ownership token.
- `claim_pending_events` returns `(event_id, lease_token)` pairs.
- Event completion and retry/dead-letter transitions use conditional updates requiring the same active lease token.
- If a worker's lease has been reclaimed, its stale claim is ignored; if ownership changes during processing, the conditional finalization fails and the message transaction is rolled back.
- Added regression coverage for stale-worker rejection and updated the opt-in PostgreSQL worker concurrency test for tokenized claims.

## Verification

Run the API and web test suites with `PYTHONPATH=apps/api pytest -q apps/api/tests apps/web/tests`. The PostgreSQL two-worker test requires a dedicated migrated database configured through `RANI_TEST_POSTGRES_URL`; SQLite tests do not replace that verification.

## Remaining external verification

- Run the opt-in two-worker test against real PostgreSQL.
- Validate migrations against PostgreSQL and exercise the Docker Compose PostgreSQL/Redis stack.
- Complete frontend reproducible install/build and live provider OAuth/webhook tests.
