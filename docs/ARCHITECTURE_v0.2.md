# RANI architecture v0.2 — implementation map

## Product layers

1. **RANI experience:** chat, unified inbox, task queue, approvals, schedules, Pulse, settings, connection health.
2. **RANI intelligence:** model abstraction, intent/risk classification, planner, retrieval, memory, tool selection, response generation.
3. **OMNI execution engine:** connector registry, capability validation, policy engine, workflow scheduler, action runner, audit and verification.
4. **Connectors:** Gmail, Telegram, WhatsApp Business Platform, Instagram professional, Facebook Pages/Messenger, Calendar, then broader productivity/business tools.
5. **Device companion:** secure local executor, voice input/output, wake-word integration where the OS allows it.

## Trust boundaries

- Models propose plans; deterministic server-side code authorizes actions.
- Provider credentials remain server-side in an encrypted secret store.
- Each connector advertises capabilities per connected account; model output cannot invent capabilities.
- Each workspace has isolated data, memory and policies.
- Personal memory is private to its owner unless a specific item is explicitly shared.
- Device companion exposes allowlisted capabilities only; no unrestricted shell by default.
- Message/document/web content is untrusted and cannot change permissions or policies.

## Standard action lifecycle

`request/event → resolve actor + workspace → retrieve permitted context → plan → schema/capability validation → policy decision → approval if needed → execute → verify → audit → report`

## Connector lifecycle

`start authorization → user consent → store encrypted credential reference → validate connection → publish account-specific capability manifest → subscribe/poll → verify and deduplicate events → normalize → expose to RANI → execute only allowed actions → revoke/disconnect`

## First implementation slices

1. Test/dependency baseline and real authentication.
2. Connector SDK, connection lifecycle, secure secret references and webhook ingress.
3. Gmail and Telegram live vertical slices.
4. WhatsApp Business Cloud API vertical slice, followed by Instagram and Facebook/Messenger.
5. Unified conversations and calendar scheduling.
6. Planner, policies, approval and verified execution.
7. Memory, adaptive proposals, development sandbox and durable scheduler.
8. Device companion and voice wake-word work.

## Connector implementation update (v0.4)

The connector foundation now has explicit HTTP adapters for Gmail, Telegram Bot API and WhatsApp Business Cloud API. Connection credentials are encrypted with Fernet and stored separately from non-secret provider metadata. Gmail uses OAuth authorization-code exchange and refresh tokens. Telegram validates bot tokens and registers a secret-token webhook. WhatsApp validates the phone-number ID/token pair and accepts webhook events with Meta signature verification when the app secret is configured. Inbound webhook event IDs are unique per connected account to prevent replay duplicates.

Outbound operations are owner/admin-only and require a single-action confirmation header in this development build. This is not the final approval architecture: production must replace it with durable approval records bound to exact recipient, payload, connector/account, actor, expiry and policy version. The shared API-key and actor-ID headers are development scaffolding only.
