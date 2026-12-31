# RANI v0.68 implementation status

## Purpose

Make the PostgreSQL-only two-worker webhook claim test straightforward and
safe to run against a dedicated database.

## Changes

- Added an opt-in `postgres-test` Docker Compose service on loopback port
  `55432`, with its own database, credentials, health check, and named volume.
  It does not share the normal development `omni_postgres` volume.
- Added `scripts/run_postgres_concurrency_test.sh` to start the isolated test
  service, wait for readiness, apply Alembic migrations, and run the actual
  PostgreSQL concurrency test.
- Added `docs/POSTGRES_CONCURRENCY_TEST.md` with local Docker and hosted
  dedicated-database instructions.
- Updated README with the repeatable test procedure.

## Verification performed in this environment

- Full API + web test suite: **175 passed, 1 skipped**.
- Python compilation: passed.
- Alembic migration head: `0015_webhook_lease_tokens`.
- Offline migration SQL generation: passed (generated using the configured
  SQLite dialect; this is not evidence of a PostgreSQL migration run).
- Compose YAML parsed and isolated service configuration checked.
- Test runner shell syntax: passed.

## Important outstanding limitation

The actual PostgreSQL concurrency test has **not** run here. This environment
has no Docker, PostgreSQL server/client binaries, or psycopg driver, and no
PostgreSQL test URL was supplied. The test remains skipped until the script is
run in an environment with Docker and the `.[dev,postgres]` extras installed,
or against a dedicated hosted PostgreSQL test database. Do not treat SQLite
coverage or offline SQL generation as a substitute for that run.
