# RANI / OMNI implementation status — v0.6

Date: 2026-12-29

## Delivered in v0.6

- Workspace-scoped `conversations` and `messages` persistence models and migration `0004_conversations_messages`.
- Shared message normalization for inbound Telegram and WhatsApp Business Cloud API messages.
- Provider/account-scoped deduplication for inbound events and normalized messages. Telegram message identity includes chat ID because Telegram message IDs are chat-scoped.
- Webhooks now persist the raw inbound event and normalized message in the same database transaction.
- Conversation list endpoint: `GET /v1/connections/conversations?workspace_id=...` (optional `provider`).
- Timeline endpoint: `GET /v1/connections/conversations/{conversation_id}/messages?workspace_id=...`.
- Pending-event processing endpoint for replay/recovery: `POST /v1/connections/process-pending?workspace_id=...`.
- Workspace membership checks are applied to all new read/process endpoints.

## Verification

- `PYTHONPATH=. pytest -q`: 19 passed.
- `python -m compileall -q app migrations`: passed.
- Fresh SQLite Alembic migration chain: passed through `0004_conversations_messages`.
- ZIP integrity check: passed.

## Not yet delivered / limitations

- Gmail messages are not yet normalized into this timeline; Gmail list/draft/send remain separate endpoints.
- Telegram/WhatsApp media binaries are not downloaded or stored; only content type and available text/caption metadata are normalized.
- No real provider account was connected or live webhook tested in this environment.
- Instagram and Facebook/Messenger connectors remain outstanding.
- Durable, payload-bound approval records, send idempotency ledger, production authentication, and deployment/monitoring remain outstanding.
- This is a backend milestone; the user-facing RANI UI is the next planned phase after the core conversation and action flows are ready.
