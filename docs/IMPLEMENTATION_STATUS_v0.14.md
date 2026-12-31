# RANI v0.14 — Production configuration guardrails

## Implemented
- Added startup-time production configuration validation.
- Production refuses default/short API secrets and application secrets.
- Production refuses the development actor-header fallback.
- Production requires PostgreSQL, HTTPS API and web base URLs, and a valid Fernet credential-encryption key.
- Development defaults remain usable for local work.
- Added focused tests for accepted and rejected production configurations.

## Verification
- Backend test suite and Python compile checks run for this milestone.
- This is configuration hardening, not a completed deployment or identity-provider login.
- Google OIDC login, browser cookie/session bridge, frontend build, provider credentials and production infrastructure remain outstanding.
