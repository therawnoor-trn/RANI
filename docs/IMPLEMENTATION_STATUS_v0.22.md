# RANI implementation status — v0.22

## Focus

Membership-backed workspace discovery and selection in the web application.

## Implemented

- Added a Next.js server proxy to list workspaces through the authenticated API session.
- Added a workspace-selection endpoint that validates the requested workspace against the authenticated user's membership list before setting an HttpOnly, SameSite=Lax cookie.
- The API bridge now reads the selected workspace cookie and no longer requires a fixed `RANI_WORKSPACE_ID` when a user session is present.
- The UI discovers the user's workspaces and exposes a selector when multiple memberships exist.
- Summary loading now requires a selected workspace rather than silently assuming a configured one.
- Existing API workspace membership checks remain authoritative for every resource endpoint.

## Verification

- Source archive integrity checked.
- Backend regression suite: **49 passed**.
- Python compilation: passed.
- Fresh SQLite Alembic migration chain: passed through `0007_personal_agent_profiles`.
- Frontend build/typecheck: not verified; dependency installation timed out again after 120 seconds; no successful frontend build or typecheck is claimed.

## Limitations

- No OIDC provider, registration, password recovery, or trusted identity verification callback is included.
- The workspace cookie selects only among memberships returned by the authenticated API; it is not an authorization credential.
- No deployment or live provider activity is claimed.
