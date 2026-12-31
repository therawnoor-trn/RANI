# RANI v0.69 implementation status

## Purpose

Make the dedicated PostgreSQL concurrency runner work with either its isolated
local Docker service or an explicitly supplied hosted PostgreSQL test URL.

## Changes

- Fixed the runner so `RANI_TEST_POSTGRES_URL` bypasses Docker startup and
  readiness checks, then uses that URL for Alembic and the real integration
  test.
- Added an early, actionable check when the selected psycopg 3 driver is not
  installed, instead of allowing Alembic to fail with a Python import trace.
- Updated the PostgreSQL concurrency test guide and README to document the
  hosted-URL one-command path.

## Verification performed in this environment

- API test suite: **137 passed, 1 skipped**. The skipped test is the opt-in
  PostgreSQL worker concurrency test.
- Python compilation: passed.
- Alembic migration head: `0015_webhook_lease_tokens`.
- Runner shell syntax: passed.
- External-URL control flow: verified that a supplied URL bypasses Docker.
- Driver preflight: verified that the runner exits with a clear install
  instruction when psycopg is absent.
- Neon PostgreSQL 18.7: a prior SQL-level `FOR UPDATE SKIP LOCKED` claim check
  assigned 12 distinct rows across two worker claim calls (6 each).

## Outstanding verification

The exact RANI SQLAlchemy/pytest two-worker integration test has **not** run.
The Python runtime has no psycopg driver, no cached wheel, and package-index
network access failed. The Neon SQL-level check validates PostgreSQL locking
behavior but does not replace the application integration test. Run the
one-command script with a dedicated migrated test URL and the API `postgres`
extra installed to close this final gap.
