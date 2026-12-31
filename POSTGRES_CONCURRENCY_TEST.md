# PostgreSQL worker concurrency test

The two-worker test must run against PostgreSQL. SQLite is not a substitute for
PostgreSQL row locks or `FOR UPDATE SKIP LOCKED` behavior.

## One-command local setup (Docker)

From the repository root, install the API test and PostgreSQL driver extras in
the active Python environment:

```bash
cd apps/api
python -m pip install -e '.[dev,postgres]'
cd ../..
./scripts/run_postgres_concurrency_test.sh
```

The script starts the `postgres-test` Compose profile on `127.0.0.1:55432`,
waits for readiness, applies all Alembic migrations to the dedicated
`rani_concurrency_test` database, and runs only the PostgreSQL concurrency
test. The test service uses a separate Docker volume (`rani_postgres_test`)
and does not share the normal `omni` database volume.

The local test credentials are intentionally development-only and must never
be reused for a deployed service or exposed on a public network. The test DB
is bound to loopback only.

## Existing PostgreSQL instance / hosted test database

Provide a dedicated, disposable PostgreSQL database URL through
`RANI_TEST_POSTGRES_URL`. It must not point at production or a database with
user data. Install the PostgreSQL driver extra, then run the same one-command
runner; when the URL is present, the runner skips Docker and applies Alembic
migrations to that URL before running the test:

```bash
cd apps/api
python -m pip install -e '.[dev,postgres]'
cd ../..
export RANI_TEST_POSTGRES_URL='postgresql+psycopg://USER:PASSWORD@HOST/DBNAME?sslmode=require'
./scripts/run_postgres_concurrency_test.sh
```

Use SQLAlchemy's `postgresql+psycopg://` URL form and a direct (non-pooled)
connection for migrations. The test creates uniquely
prefixed user/workspace/account/event rows and removes those rows afterward;
it does not drop schemas or tables.

## Expected result

The test creates 12 pending events and starts two workers concurrently, each
claiming a batch of six. It asserts both batches contain six events, their IDs
do not overlap, their union contains all 12 events, and every claim has an
ownership token.
