# RANI v0.51 — production sign-in configuration gate

## Changes

- Production configuration now refuses to start unless a complete OpenID Connect sign-in configuration is supplied: HTTPS issuer, client ID, client secret, and HTTPS callback URL.
- This closes a launch-readiness gap where the API could pass its production secret/database checks while still having no configured identity provider for real user sign-in.
- Added regression cases for each missing OIDC value and an insecure HTTP callback.
- Development defaults remain available for local development and tests.

## Verification

- Full API + web test suite: **134 passed**.
- Python compileall: passed.
- Release archive integrity: to be verified after packaging.

## Limitations

- No identity provider is configured in this environment; real OIDC login, callback, account linking, and session lifecycle remain unverified.
- Docker runtime, PostgreSQL migration execution against a live PostgreSQL service, frontend production build, provider credentials, public HTTPS webhooks, and deployment remain unverified.
- This is a configuration safety gate, not a production deployment or a claim that RANI is launch-ready.
