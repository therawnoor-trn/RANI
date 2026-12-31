# RANI implementation status — v0.27

## Focus
Harden the local container runtime and add an explicit web readiness endpoint.

## Implemented
- API container now creates and runs as a dedicated non-root `rani` user (UID 10001).
- Added a Next.js `/api/health` endpoint returning a small service health response.
- Added a Compose web healthcheck that probes the actual HTTP endpoint.
- Enabled a minimal init process for API and web containers to handle signals and reap child processes.
- Added regression checks for these container/runtime guarantees.

## Verification
- `python -m pytest -q apps/api/tests apps/web/tests`: 65 passed.
- Python compilation: passed.
- Docker Compose YAML parsed successfully; web healthcheck structure verified.
- Docker image build and live container smoke test: not run; Docker CLI is not installed in this environment.
- Next.js production build: not run; npm dependencies are not installed and registry access previously failed.

## Known limitations
- Redis is provisioned in Compose but is not yet consumed by application code; no background queue is claimed.
- Local Compose defaults are development-only. Replace all secrets and disable development actor-header authentication before any network-exposed deployment.
- No OIDC provider credentials or live Gmail/Telegram provider credentials are configured.
