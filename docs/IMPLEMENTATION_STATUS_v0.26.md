# RANI implementation status — v0.26

## Focus

Make the project straightforward to run locally as a complete stack, rather than leaving setup scattered across separate manual instructions.

## Implemented

- Added an API Dockerfile using Python 3.12, installing the API with PostgreSQL driver support.
- API container applies Alembic migrations before starting Uvicorn.
- Added a multi-stage Next.js Dockerfile with dependency, build, and non-root runtime stages.
- Enabled Next.js standalone output for the production container.
- Expanded Docker Compose to include PostgreSQL, Redis, API, and web services with health checks and startup dependencies.
- Bound local service ports to loopback (`127.0.0.1`) by default.
- Added a root `.env.example` for the Compose stack and updated the README with local run instructions and security caveats.

## Verification

- `python -m pytest -q apps/api/tests apps/web/tests`: **62 passed**.
- Python compilation: passed.
- Docker Compose YAML parsed and service/dependency structure checked: passed.
- Docker image build / `docker compose config`: not run because Docker is not installed in this environment.
- Next.js production build: not verified. `npm install` was attempted but timed out; no successful build is claimed.

## Limitations

- This is a local development stack, not a production deployment.
- Container image builds require Docker and network access (or preloaded base images/dependency caches).
- No real OIDC provider is configured; sign-in remains dependent on provider credentials and registered callback configuration.
- No live Gmail, Telegram, WhatsApp, Instagram, or Facebook provider connection was exercised.
- The Next.js Dockerfile assumes dependency installation and build succeed in the user's environment; this remains to be verified with Docker available.
- Development authentication defaults are for local use only and must not be exposed publicly.

## Next

1. Build and launch the Compose stack on a machine with Docker and registry access.
2. Fix any actual Next.js build/type errors surfaced by the real build.
3. Run browser-to-API smoke tests and validate session/workspace onboarding.
4. Configure one OIDC provider and exercise real sign-in.
5. Begin authorized Gmail and Telegram live connection tests.
