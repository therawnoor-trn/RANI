# RANI implementation status — v0.25

## Focus

Provider-neutral OpenID Connect (OIDC) sign-in foundation. The implementation is deliberately disabled until an operator configures an issuer and client credentials.

## Implemented

- Optional `RANI_OIDC_ISSUER`, `RANI_OIDC_CLIENT_ID`, `RANI_OIDC_CLIENT_SECRET`, and `RANI_OIDC_REDIRECT_URI` configuration; partial configuration is rejected.
- OIDC discovery from the configured issuer, exact issuer validation, and HTTPS-only authorization/token/JWKS endpoints.
- Authorization Code flow with PKCE S256, unpredictable state and nonce, a ten-minute server-side transaction, and a browser-binding HttpOnly/SameSite=Lax cookie.
- Atomic one-time transaction consumption before code exchange to prevent callback replay.
- Authorization code exchange and ID-token validation against discovered JWKS, with issuer, audience, signature, expiry, nonce, and verified-email checks. Multi-audience tokens must have the configured client as `azp`.
- External identity linking by immutable `(issuer, subject)`; new users are created only from a verified provider email. A verified email already owned by a different RANI account is rejected.
- Successful verification issues a high-entropy opaque RANI session using the existing hashed/revocable session store.
- Migration `0008_oidc_identity` adds identity links and short-lived login transactions.

## Verification

- Backend and web source regression suite: 59 passed.
- Python compilation: passed.
- Fresh SQLite Alembic migration chain through `0008_oidc_identity`: passed.
- API OpenAPI registration check for OIDC start/callback routes: passed.
- Frontend production build remains unverified because package installation previously failed on DNS resolution of `registry.npmjs.org` (`EAI_AGAIN`).

## Not yet implemented / limitations

- No identity provider has been selected or configured; no real external sign-in was exercised.
- The frontend login screen and browser-side token-to-HttpOnly-cookie handoff are not yet wired to these endpoints.
- Provider-specific account recovery, MFA policy, logout-at-provider, and account unlinking are not implemented.
- Production PostgreSQL concurrency testing, rate limiting, operational monitoring, and key rotation remain required.
- No deployment or live provider activity is claimed.

## v0.25 additions — browser sign-in integration

- Added a RANI login page with a provider-neutral sign-in entry point.
- Added a same-origin OIDC handoff receiver. The API callback delivers the opaque session token to the configured web origin in an auto-submitted POST form (not a URL); the web server verifies the token against the API before setting an HttpOnly, SameSite=Lax cookie.
- Added no-store and no-referrer response headers on the handoff, and a restrictive callback-page CSP.
- Dashboard checks the server-side session endpoint and redirects unauthenticated configured deployments to `/login`. API-unconfigured preview mode remains accessible for UI development.
- Added source-level regression checks for origin validation, server-side session verification, cookie flags, and avoiding URL token transport.

## v0.25 verification

- `python -m pytest -q apps/api/tests apps/web/tests`: **62 passed**.
- Python compilation: passed.
- Frontend production build remains unverified: Next.js/React dependencies are not installed in this environment, and the earlier npm registry lookup failed due DNS/network resolution. No successful `next build` is claimed.
- No OIDC provider credentials, real provider login, or production deployment were exercised.

## Configuration needed for a real sign-in test

- API: set `RANI_OIDC_ISSUER`, `RANI_OIDC_CLIENT_ID`, `RANI_OIDC_CLIENT_SECRET`, and `RANI_OIDC_REDIRECT_URI` to the provider's registered API callback URL (`/v1/auth/oidc/callback`).
- API: set `RANI_WEB_BASE_URL` to the exact public web origin; this is the destination for the secure POST handoff and must match the browser origin.
- Web: set `RANI_API_BASE_URL`, `RANI_API_KEY`, and `RANI_API_PUBLIC_URL` (browser-reachable API origin).
- Register the exact API callback URI with the OIDC provider. Use HTTPS outside local development.
