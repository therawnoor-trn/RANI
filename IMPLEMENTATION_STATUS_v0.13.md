# RANI implementation status — v0.13

## Authentication foundation

- Added `user_sessions` with opaque random session tokens represented in storage only by SHA-256 hashes.
- Added bounded session lifetime (1 hour to 30 days), expiry validation and revocation.
- Added session introspection (`GET /v1/auth/session`) and logout (`DELETE /v1/auth/session`) endpoints. They require a valid bearer token or `X-RANI-Session` token.
- Added a shared actor identity resolver. Workspace, connection and approval routes now resolve identity from a valid session token. The legacy `X-Actor-ID` header is accepted only when `environment=development` and `allow_dev_actor_header=true`.
- Added Alembic migration `0006_user_sessions`.

## Verification

- Backend tests: 28 passed.
- Python compileall: passed.
- Fresh SQLite Alembic migration chain through `0006_user_sessions`: passed.

## Important limitations

- This is the session/security foundation, not a complete sign-in flow. No OIDC provider, login screen, identity callback, account linking or MFA flow is configured yet.
- `issue_session()` is an internal service intended to be called only after a trusted identity provider has verified the user. No public endpoint issues sessions.
- The server-to-server `X-API-Key` bridge remains in place for the web/API proxy. Keep it server-side; do not expose it to browser code.
- Development actor-header fallback must be disabled in non-development deployments. Set `ALLOW_DEV_ACTOR_HEADER=false` and `ENVIRONMENT=production`.
- Frontend build and live provider integration remain unverified; no deployment or live sends are claimed.

## Next milestone

Connect a trusted OIDC provider and callback to `issue_session()`, establish secure browser session handling (HttpOnly, Secure, SameSite cookie and CSRF protections), then build the approval review UI on top of authenticated sessions.
