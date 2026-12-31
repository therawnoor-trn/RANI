# RANI implementation status — v0.23

## Focus

Browser request security and removal of the last fixed-workspace fallback.

## Implemented

- Added a shared exact-origin guard for browser-facing state-changing Next.js routes.
- Applied origin checks to session revocation, workspace selection, and Personal Agent profile create/update/delete.
- The session-cookie exchange retains its existing same-origin check.
- Missing Origin headers are rejected for these browser mutation routes rather than treated as trusted.
- Removed `RANI_WORKSPACE_ID` from web runtime configuration and `.env.example`; workspace selection now comes only from the authenticated user's membership-backed selection cookie.
- Added source-level regression tests to ensure mutation routes remain guarded and no fixed workspace fallback returns.

## Verification

- Backend regression suite: 49 passed.
- Added web source-security regression checks: 4 passed.
- Python compilation: passed.
- ZIP integrity: passed.
- Frontend production build and TypeScript check: not verified. `npm install` failed because the environment could not resolve `registry.npmjs.org` (`EAI_AGAIN`); global `tsc` therefore reported missing Next/React/Node type dependencies. This is an environment dependency-fetch blocker, not a successful frontend check.

## Limitations

- No OIDC provider, registration, password recovery, or trusted identity verification callback is included.
- Session issuance still depends on an upstream trusted identity-verification process that has not yet been integrated.
- No deployment or live provider activity is claimed.
