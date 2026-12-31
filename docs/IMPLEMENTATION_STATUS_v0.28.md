# RANI implementation status — v0.28

## Focus: browser session origin enforcement

### Changes
- Hardened the legacy Next.js browser session-cookie exchange route to use the shared exact-origin guard.
- The shared guard rejects both missing Origin headers and origins that do not exactly match the request's web origin.
- Hardened the FastAPI session-cookie exchange and logout endpoints: both now require an Origin header matching the configured `WEB_BASE_URL` (after trailing-slash normalization).
- Updated session tests to send the expected same-origin header and added explicit missing-Origin rejection tests for cookie exchange and logout.
- Tightened static web security tests so cookie-authenticated mutation routes must call the shared guard, rather than accepting a weaker inline check.

### Verification
- `python -m pytest -q apps/api/tests apps/web/tests`: **67 passed**.
- `python -m compileall -q apps/api/app`: passed.
- Frontend dependency installation attempted with npm; blocked by DNS/network error `EAI_AGAIN` resolving `registry.npmjs.org`. Consequently Next.js build/typecheck remains unverified.
- Docker is not installed in the build environment; Docker image build and Compose startup remain unverified.
- No deployment or live identity-provider/provider connection tests were performed.

### Known limitations
- OIDC still requires an actual provider's issuer, client ID/secret and registered redirect URI.
- Gmail/Telegram live authorization still requires provider credentials and configuration.
- Docker Compose is a local development stack, not a production deployment.
