# RANI implementation status — v0.5

**Status:** Connector foundation implemented; not yet a live connected deployment.

## Verified in this build

- FastAPI foundation, workspace membership checks, connector capability registry.
- Gmail OAuth start/callback with signed, expiring state; Gmail profile lookup, message listing, draft creation, send, and refresh-token support.
- Telegram bot-token validation, webhook registration, inbound webhook persistence with secret-token validation and event deduplication, and message sending.
- WhatsApp Business Cloud API credential validation, inbound webhook verification/signature support, inbound event persistence/deduplication, and text sending.
- Provider credentials encrypted at rest using Fernet; connection listings never return credential material.
- Workspace-scoped connection management and disconnect/revocation.
- External sends restricted to workspace owners/admins and require an explicit per-request confirmation header.
- Alembic migrations for encrypted connection credentials and inbound webhook events.

## Test evidence

- `PYTHONPATH=. pytest -q`: **16 passed**.
- Python compile check: passed.
- Fresh SQLite Alembic migration chain through `0003_inbound_events`: passed.
- ZIP archive integrity: passed after packaging.
- Live Gmail, Telegram and Meta API calls: **not tested**; real credentials and public webhook deployment were not available.

## Still outstanding

- Replace `X-API-Key` + `X-Actor-ID` development auth with real user authentication/OIDC and secure sessions.
- Durable action approval records, exact-payload approval binding, send idempotency and full policy enforcement.
- Gmail incremental history sync and attachment handling.
- Unified normalized conversation/message model and inbound event processing pipeline.
- Telegram historical retrieval and media support.
- WhatsApp template messages, delivery/read status, media and production webhook setup.
- Instagram professional messaging and Facebook Messenger/Page integrations.
- Token rotation/revocation hardening, secrets manager integration, production monitoring and deployment.
- RANI planner/model integration, memory, schedules, adaptive learning, RANI Pulse, desktop/mobile companion and wake-word voice.

## Security warning

This is a local engineering build. Do not deploy publicly until real authentication, durable approval enforcement, secrets management, rate limiting, audit review, webhook configuration, and provider compliance checks are complete. Set non-default secrets and configure `WHATSAPP_APP_SECRET` in production so Meta webhook signatures are verified.
