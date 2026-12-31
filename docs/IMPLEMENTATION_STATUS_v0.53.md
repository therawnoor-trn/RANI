# RANI v0.53 — OIDC identity-claim hardening

## Changes
- Hardened OIDC ID-token claim validation: if an `azp` (authorized-party) claim is present, it must match RANI's configured client ID, even when `aud` contains only one value.
- Preserved the stricter multi-audience rule: a token with multiple audiences must include a matching `azp`.
- Reject empty or non-string subject and email claims, in addition to requiring `email_verified` to be exactly `true`.
- Added six regression cases covering valid single/multiple audiences, conflicting/missing authorized party, and empty identity fields.

## Verification
- Full API + web test suite: **143 passed**.
- Python compilation: passed.
- Alembic migration graph: 13 revisions, one head (`0013_worker_heartbeats`); `alembic heads` and `alembic history` passed.
- Frontend dependency installation was attempted but timed out; no frontend production build is claimed.
- Docker and local PostgreSQL executables are unavailable in this environment; PostgreSQL runtime migration and Compose startup remain unverified.
- No live OIDC provider or live messaging-provider tests were performed.

## Remaining launch blockers
- Validate migrations and concurrency against a real disposable PostgreSQL instance.
- Install frontend dependencies and run the production Next.js build in a network-enabled environment.
- Run the full Compose stack and verify worker restart/recovery behavior.
- Configure a real OIDC provider and perform end-to-end login, logout and revocation tests.
- Complete live provider webhook and outbound delivery tests with approved test accounts, plus deployment/operations readiness checks.
