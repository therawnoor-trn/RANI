# RANI

RANI is the user-facing AI operations and communications platform. This repository contains the API, web application, database migrations, tests, and deployment configuration.

## Layout
- `app/` — FastAPI backend and orchestration services
- `migrations/` — Alembic database migrations
- `web/` — Next.js web application and server-side API proxy
- `tests/` — backend and security tests

## Local development
Requirements: Python 3.11+, Node.js 22+, PostgreSQL 16+, and Docker Compose.

1. Copy `.env.example` to `.env`; keep development-only values local.
2. Start PostgreSQL: `docker compose up -d postgres`.
3. Install API dependencies: `pip install -e ".[dev,postgres]"`.
4. Apply migrations: `alembic upgrade head`.
5. Start API: `uvicorn app.main:app --reload`.
6. Start web: `cd web && npm install && npm run dev`.

API health: `/health`. Web health: `/api/health`.

## Deployment
- API + webhook worker: Railway, using the repository-root `Dockerfile`.
- Web: Railway (selected production path), service root directory `web`; Vercel is optional.
- Database: Neon PostgreSQL.

Production requires unique API/app secrets, a valid Fernet credential-encryption key, PostgreSQL credentials, HTTPS URLs on a domain the owner controls, authenticated SMTP with a verified sender, and complete Google OIDC credentials. Keep all provider credentials in Railway's encrypted variables; never commit `.env` or secrets.

## Tests
`pytest` runs the API suite. The real two-worker PostgreSQL concurrency test is opt-in and requires a dedicated disposable database through `RANI_TEST_POSTGRES_URL`; never point it at production.
