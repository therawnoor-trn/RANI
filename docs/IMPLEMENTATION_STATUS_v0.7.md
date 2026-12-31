# RANI implementation status — v0.7

**Status:** Gmail now feeds the unified conversation engine alongside Telegram and WhatsApp Business. This remains a local engineering build, not a live deployed product.

## Verified in this build

- Gmail OAuth connection, encrypted token storage and refresh-token handling.
- Gmail bounded initial backfill into normalized conversations/messages.
- Gmail incremental sync through the Gmail History API, with stored history cursor and recovery backfill when Google reports an expired cursor.
- Gmail message parsing for headers, thread IDs, text bodies, message timestamps and sent-vs-received direction.
- Telegram and WhatsApp Business inbound webhook normalization into the same conversation/message schema.
- Provider/account-scoped message deduplication and workspace-scoped conversation APIs.
- Conversation list and message timeline endpoints shared across Gmail, Telegram and WhatsApp Business.
- Existing connector credential encryption, webhook verification and send safeguards retained.

## Test and migration evidence

- `PYTHONPATH=. pytest -q`: **23 passed**.
- Python compile check: passed.
- Fresh SQLite Alembic migration chain through `0004_conversations_messages`: passed.
- Gmail sync endpoint tested with mocked provider responses, including initial and incremental paths.
- Live Gmail, Telegram and Meta provider calls remain **unverified** because real provider credentials and public HTTPS webhook deployment are not configured.

## Important limitations / next gates

- Gmail sync is bounded per request (up to 100 messages); pagination and attachment retrieval are not yet implemented.
- Gmail History API cursor recovery is implemented, but production monitoring/retry scheduling is not.
- Telegram historical retrieval and media download remain outstanding.
- WhatsApp delivery/read status, templates and media remain outstanding.
- Instagram professional messaging and Facebook Pages/Messenger integrations remain outstanding.
- Real authentication/OIDC, durable exact-payload action approvals, send idempotency ledger, secrets manager, rate limiting and production observability remain outstanding.
- RANI planner/model orchestration, memory, schedules, UI, device companion and voice are not yet implemented.

## Security warning

Do not expose this API publicly. Replace the development API-key/actor-header authentication, implement durable approvals and idempotency, configure production secrets and webhook signatures, and complete provider compliance checks before deployment.
