# RANI implementation status — v0.21

## Focus

Browser session transport and identity enforcement foundation. This release removes the static `RANI_ACTOR_ID` assumption from the Next.js server bridge and forwards a per-user session cookie to the API.

## Implemented

- API session-cookie exchange for an opaque session token that has already been issued after trusted identity verification.
- `rani_session` cookie is HttpOnly, SameSite=Lax, path-wide, and expiry-bounded to the server-side session. Secure is enabled in production.
- API session inspection accepts the cookie; logout revokes the server-side session and clears the cookie.
- API identity dependency accepts the cookie in addition to the existing Authorization and server session-header paths.
- Cross-origin session establishment and logout are rejected when the supplied Origin does not match the configured web origin.
- Next.js server-side auth routes support session verification, cookie establishment from a verified bearer token, and logout.
- Workspace summary, conversation detail, and Personal Agent proxies now forward the session cookie; they no longer use a configured static actor ID.
- Added a shared server-only API bridge helper and TypeScript path alias.
- Updated the web environment example and README.

## Verification

- Backend regression tests: 49 passed.
- Python compilation: passed.
- Fresh migration-chain verification: passed through `0007_personal_agent_profiles`.
- Frontend production build and TypeScript check: not verified because `apps/web/node_modules` is absent; the global TypeScript run failed on missing Next.js, React, and Node type packages. No application-level frontend type errors can be distinguished until dependencies are installed.

## Important limitations

- This is not a complete sign-in system. There is no OIDC provider configuration, authorization-code callback, account linking, registration, password recovery, or trusted identity verification flow yet.
- Cookie establishment requires a bearer token that has already been issued after trusted identity verification. Do not create sessions from an unverified email, user ID, or client-supplied profile.
- The Next.js cookie flow is a server-side foundation and still needs to be connected to a real authentication callback.
- `RANI_WORKSPACE_ID` remains a server configuration value; production multi-workspace selection should be resolved from the authenticated user's memberships rather than a fixed environment value.
- The backend development actor-header fallback remains development-only and must be disabled in production.
- No deployment, external identity provider, billing, or live connector activation is claimed.
