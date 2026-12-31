# RANI v0.19 — Personal Agent data and entitlement foundation

## Implemented
- Added server-side workspace plan fields (`plan_code`, `subscription_status`), defaulting existing workspaces to free/inactive.
- Added Personal Agent API gate: workspace must be a member-accessible `personal` workspace with an active `personal_plus` entitlement. UI-only gating is not trusted.
- Added user-owned relationship profiles with encrypted relationship context and boundaries, reply style, and `draft_only` autonomy.
- Added create/list/update/delete API routes. Reads and mutations are scoped to the authenticated actor and workspace; another user cannot list or change the profile.
- Added migration `0007_personal_agent_profiles`. Existing workspaces receive no paid entitlement by default.
- Autonomous and assisted modes are rejected by the API; no message connector is called and no background reply execution exists.

## Important limitations
- Billing provider/webhooks and subscription lifecycle management are not implemented. `personal_plus` entitlement is a backend gate foundation, not a purchasable plan yet.
- The profile API uses the project's existing identity dependency. Development actor-header auth remains development-only; production OIDC/session onboarding remains outstanding.
- Encrypted profile data uses the configured Fernet key. Production key management/rotation and retention policy remain required.
- The current frontend still stores its prototype form locally and is not yet wired to these endpoints.
- Frontend build remains unverified because npm dependency installation timed out.

## Verification
- Backend regression suite: **45 passed**.
- Python compilation: passed.
- Fresh SQLite Alembic migration chain through `0007_personal_agent_profiles`: passed.
- ZIP integrity: to be checked after packaging.

## Next steps before activation
1. Complete production authentication and account/workspace lifecycle.
2. Integrate billing and signed subscription webhooks before granting paid entitlements.
3. Wire frontend profile management to the authenticated API and show explicit subscription status.
4. Add consent, retention controls, encryption-key rotation and audit events.
5. Keep all sending disabled until provider policy, recipient disclosure, human escalation, rate limits and kill-switch controls are implemented and tested.
