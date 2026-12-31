# RANI implementation status — v0.29

## Focus: operational documentation and clean release packaging

### Changes
- Corrected the root README to describe the current browser session and OIDC handoff rather than obsolete milestone behaviour.
- Corrected the documented OIDC environment variable names to match the actual API settings and Docker Compose configuration (`OIDC_*`, not `RANI_OIDC_*`).
- Removed stale instructions to configure a fixed `RANI_WORKSPACE_ID`; workspace selection is membership-backed and session-scoped.
- Documented which values belong to the API/root environment versus the server-only Next.js environment.
- Updated the README's current status pointer to v0.28.
- Removed the redundant nested v0.27 source snapshot that had been accidentally carried inside the v0.28 release archive. The top-level project source is unchanged by this cleanup.

### Verification
- `python -m pytest -q apps/api/tests apps/web/tests`: **67 passed**.
- `python -m compileall -q apps/api/app`: passed.
- ZIP integrity: passed (`zipfile.testzip()` returned `None`); 256 entries, 354,148 bytes.
- Frontend build and Docker build remain environment-dependent and are not claimed.

### Known limitations
- No OIDC provider credentials are configured; live sign-in is not verified.
- No Gmail, Telegram, or Meta provider credentials/webhook deployment are configured; live integrations are not verified.
- Frontend dependency installation and production build have previously been blocked by registry DNS/network access.
- No deployment has been performed.
