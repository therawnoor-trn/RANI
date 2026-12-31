# RANI v0.18 — Personal Agent concept scaffold

## Added
- Added a dedicated **Personal Agent** workspace section, framed as a planned paid Personal-tier feature.
- Added per-relationship context fields: relationship type, shared context, explicit boundaries, preferred reply style, and an autonomy selector.
- Added browser-local persistence for the concept profile. The profile is not synced to an account or backend.
- Kept the feature non-operational: activation is disabled, autonomous and assisted modes are disabled, and no provider read/send API is called.
- Added explicit UI language that RANI is not reading private conversations or sending messages in the background.
- Added a trust requirement to the concept: no covert impersonation; if RANI eventually sends messages, recipients must be told that RANI is assisting or replying on the user's behalf. Sensitive or ambiguous conversations should be escalated to the user.

## Scope and commercial intent
- This concept is intended for the **Personal workspace only** and planned as a **paid Personal-tier feature from launch**.
- No billing, subscription enforcement, workspace entitlement checks, AI style-learning pipeline, message monitoring, or autonomous reply execution is implemented in this milestone.
- The present UI is a product/UX scaffold and local profile editor only. It must not be marketed as a working auto-reply capability yet.

## Verification
- Backend regression suite: 39 passed.
- Python compileall: passed.
- Frontend production build / TypeScript check: not run; npm dependency installation timed out and node_modules is unavailable.
- ZIP integrity: checked after packaging.

## Next engineering requirements before activation
1. Add server-side subscription entitlements and enforce Personal-only scope in the API, not merely in the UI.
2. Add encrypted, user-owned relationship profiles with retention/deletion controls and per-contact isolation.
3. Implement explicit opt-in and a permission matrix for draft, assisted, and autonomous modes.
4. Build a user-approved writing-style profile from user-authorized samples; do not infer sensitive traits or use it for covert impersonation.
5. Add clear recipient disclosure, audit history, per-contact pause/block controls, rate limits, and a global kill switch.
6. Escalate sensitive, emotionally charged, high-impact, or ambiguous messages to the user.
7. Integrate only through official, user-authorized provider APIs and respect platform policies.
