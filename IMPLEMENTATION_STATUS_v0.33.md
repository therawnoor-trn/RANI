# RANI implementation status — v0.33

## Focus: approval-gated Facebook Messenger and linked Instagram replies

### Implemented
- Replaced disabled/sample-only Connections cards with real authenticated connection controls.
- Added same-origin Next.js server routes for connection listing, Gmail OAuth initiation, Telegram connection, WhatsApp Business connection, Gmail sync and account disconnect.
- The browser never receives the API bridge key. Provider tokens are submitted to the same-origin server endpoint and forwarded server-to-server; the API validates and encrypts them.
- Connection listing shows safe metadata only; credential ciphertext is not exposed.
- Gmail OAuth callback now redirects back to the RANI workspace after successful authorization and the UI displays a completion message.
- Added live account list, connected status, Gmail sync action, disconnect confirmation, busy/error/success states, responsive forms and explicit setup guidance.
- Added workspace-bound, short-lived, single-use provider OAuth transactions for both Google and Meta (state hashes are stored; callbacks consume state before exchanging authorization codes).
- Added Facebook Login OAuth initiation, short-lived-to-long-lived token exchange, managed Page discovery, encrypted Page-token storage, and linked Instagram professional-account discovery.
- Added separate `facebook_messenger` and `instagram_messaging` account records; credentials are encrypted and never exposed in connection listings.
- Replaced disabled Instagram/Facebook cards with real Meta authorization controls and callback status messaging.
- Added public OAuth callback routing and public provider webhook routing. OAuth callbacks rely on one-time random state stored as a hash bound to a workspace and actor; webhooks rely on provider-specific secret verification.
- Added Meta webhook verification, `X-Hub-Signature-256` validation, event deduplication and normalization into the unified conversation/message model for Facebook Page Messenger and linked Instagram messaging events.
- Added the Messenger Platform text Send API adapter for Facebook Pages and linked Instagram professional accounts, using Page-scoped access tokens and the Page `/messages` endpoint.
- Extended durable approvals with `facebook_messenger_send` and `instagram_messaging_send`; approved payloads identify an existing RANI conversation and exact message text.
- Meta reply execution validates workspace/account/conversation binding, requires a recent inbound message, enforces the standard 24-hour response window, and records successful outbound messages in the unified timeline.
- Meta outbound sends are not exposed as unreviewed direct-send endpoints: they must pass the existing approval decision and one-time execution flow. Provider-uncertain outcomes are marked failed/ambiguous and are not blindly retried.
- Corrected provider callback/webhook reachability: Google/Meta OAuth callbacks and Telegram/WhatsApp/Meta webhooks are now outside the API-key-protected user API router; each has its own state, token or signature verification.
- Added migration `0009_provider_oauth_transactions.py` and `META_APP_ID`, `META_APP_SECRET`, `META_OAUTH_REDIRECT_URI` configuration.
- Added `docs/PROVIDER_SETUP_v0.32.md` with Meta app setup, callback, permission, webhook and review requirements.
- WhatsApp Cloud API continues to use configurable `META_GRAPH_VERSION`, defaulting to `v27.0`.

### Verification
- `python -m pytest -q apps/api/tests apps/web/tests`: **81 passed**.
- `DATABASE_URL=sqlite:////tmp/rani_v033_migration.db alembic upgrade head` from `apps/api`: all migrations from `0001` through `0009` passed on SQLite.
- `python -m compileall -q apps/api/app`: passed.
- `python -m py_compile apps/api/app/api/routes/connections.py`: passed.
- TypeScript compiler was invoked, but a meaningful typecheck/build cannot run because Next.js/React/type packages are not installed. `npm install` failed with DNS `EAI_AGAIN` resolving `registry.npmjs.org`; the remaining compiler diagnostics are missing-dependency/type-environment errors, not a verified app build.
- ZIP integrity checked after packaging.

### External prerequisites / not claimed complete
- Gmail requires a Google Cloud OAuth client, Gmail API enablement, exact HTTPS callback registration and any required Google consent-screen verification.
- Telegram requires a user-owned bot token and a publicly reachable HTTPS webhook host.
- WhatsApp Business requires Meta app/business setup, phone-number ID, suitable access token, public webhook configuration and signature secret.
- Live Meta authorization and webhook delivery have not been tested with a real Meta app. Sending through Facebook/Instagram is not implemented yet; inbound event ingestion is implemented but requires Meta webhook subscriptions and App Review as applicable.
- No external provider authorization, webhook delivery, production deployment, Docker build or browser E2E run was possible in this environment.
- Disconnect removes RANI's stored credential and marks the account disconnected; it does not revoke the token in the provider's own console.

### Safety boundary
A connected account does not authorize autonomous outbound messaging. Existing approval and explicit-confirmation controls remain. Do not expose the development actor-header fallback or development secrets in production.
