
# OMNI + RANI — Product Requirements & Technical Blueprint
**Version:** 0.1  
**Date:** 27 December 2026  
**Status:** Initial engineering baseline

## 1. Executive summary

**OMNI** is a multi-workspace communication and operations platform for individuals and businesses. **RANI** is its model-independent intelligence and orchestration module.

OMNI connects authorized accounts and services. RANI interprets user requests, retrieves permitted context, plans work, requests approval where required, executes approved actions through controlled connectors, verifies outcomes, and records an audit trail.

The product is not merely a unified inbox and not an unrestricted autonomous agent. Its differentiator is coordinated, permission-aware work across communication channels and business applications.

## 2. Product decisions

| Decision | Baseline |
|---|---|
| Audience | Individuals and businesses |
| Autonomy | Hybrid: routine permitted work can run automatically; consequential actions require approval |
| Product | Standalone SaaS platform |
| Platform name | OMNI |
| Intelligence module | RANI |
| First interface | Responsive web application |
| First channels | Gmail and Telegram Bot API |
| Initial model | OpenAI, behind a provider-neutral interface |
| Future model support | Anthropic and other compatible providers |
| Initial deployment | Local development; hosted beta only after security review |

## 3. Goals and non-goals

### MVP goals

1. A user can create an account and a personal workspace.
2. A user can create or join a business workspace.
3. A user can connect a Gmail account using OAuth.
4. A user can connect a Telegram bot using a bot token.
5. Incoming messages/events appear in a unified conversation interface.
6. RANI can summarize conversations and draft replies.
7. RANI can create a proposed action plan from a natural-language instruction.
8. The user can approve or reject actions that send messages.
9. Approved actions execute through a connector and return a verifiable result.
10. Every external action is recorded in an audit log.

### Explicit non-goals for MVP

- Access to personal WhatsApp accounts or private Instagram inboxes through unofficial methods.
- Full historical import of every provider's message archive.
- Autonomous cold outreach or bulk messaging.
- Voice calling or voice assistant.
- Mobile native apps.
- Multi-agent swarms.
- Payments, purchases, refunds, or financial commitments.
- Customer-facing workflow builder.
- Guaranteed identity matching across different social platforms.

## 4. Users and workspaces

### User types

- **Personal user:** manages their own authorized accounts and personal conversations.
- **Workspace owner:** controls a business workspace, connectors, members, policies and billing.
- **Workspace member:** accesses permitted conversations and actions.
- **Workspace admin:** manages members, connectors and operational settings.

### Data isolation

All business data must be scoped to an organization and workspace. Personal workspace data must not be visible to business workspaces. A user may belong to multiple workspaces, but context retrieval must always include an explicit active workspace.

Never infer that two accounts belong to the same human solely because display names match. Identity linking requires strong identifiers or user confirmation.

## 5. MVP user journeys

### Journey A — Connect Gmail

1. User opens Settings → Connections.
2. User selects Gmail.
3. Backend creates an OAuth authorization flow.
4. User authorizes requested minimum scopes.
5. Backend stores encrypted credentials and provider metadata.
6. Connector performs a test read.
7. Connection is marked active or displays a reconnect/error state.

Initial Gmail scopes should be selected only after confirming the exact read/send functionality. Avoid broad mailbox scopes unless required. Google OAuth verification may be required before public launch.

### Journey B — Connect Telegram

1. User creates a Telegram bot through BotFather.
2. User enters the bot token into a secure connection form.
3. Backend validates the token with Telegram.
4. Backend registers a webhook with a secret token.
5. Incoming updates are validated, normalized and persisted.
6. RANI can draft replies; sending is governed by workspace policy.

Telegram Bot API is bot-based. It is not an unrestricted connection to a user's entire personal Telegram account.

### Journey C — Ask RANI to handle conversations

1. User enters a request in RANI chat.
2. RANI resolves the active workspace.
3. RANI retrieves relevant conversations and business context.
4. RANI creates a structured plan.
5. Policy engine classifies each proposed action.
6. Read-only and low-risk actions may execute within granted permissions.
7. Sending or other consequential actions enter an approval queue unless the user has explicitly configured a narrow automation rule.
8. Action runner executes approved actions.
9. Connector response is checked and stored.
10. RANI reports completed, failed and skipped actions.

## 6. Architecture

### Logical components

- **Web client:** Next.js, TypeScript.
- **API:** FastAPI.
- **Identity and tenancy:** users, organizations, workspaces, memberships and roles.
- **Connector service:** provider-specific adapters behind a shared internal contract.
- **Webhook ingress:** validates signatures/secrets, deduplicates events and queues processing.
- **Message engine:** normalizes messages and conversation metadata.
- **Contact graph:** stores provider identities and user-confirmed links.
- **RANI orchestrator:** model routing, planning, context retrieval and tool selection.
- **Policy engine:** checks scopes, workspace rules, approval requirements and risk.
- **Action runner:** executes approved actions with idempotency and retries.
- **Audit service:** immutable event history for external actions and approvals.
- **PostgreSQL:** primary relational store.
- **Redis:** optional queue/cache in later MVP stages; do not add until needed.

### Architecture principle

Start as a modular monolith. Keep clear module boundaries and internal interfaces. Do not introduce microservices until measured load, deployment needs or team ownership justify them.

### Connector contract

Every connector must declare its capabilities and implement only the operations it can actually support.

```python
from typing import Protocol, Any

class Connector(Protocol):
    provider: str

    async def validate_connection(self, credentials: dict) -> dict: ...
    async def get_capabilities(self, connection_id: str) -> dict: ...
    async def list_conversations(self, connection_id: str, cursor: str | None = None) -> dict: ...
    async def list_messages(self, connection_id: str, conversation_id: str, cursor: str | None = None) -> dict: ...
    async def send_message(self, connection_id: str, conversation_id: str, content: dict, idempotency_key: str) -> dict: ...
    async def disconnect(self, connection_id: str) -> None: ...
```

A provider must never advertise unsupported operations. Capability declarations are runtime inputs to RANI's tool selection.

## 7. RANI intelligence design

### Provider abstraction

Create an `LLMProvider` interface with:
- `generate_response(...)`
- `generate_structured_output(...)`
- `supports_tool_calling()`
- `estimate_usage(...)`

Provider-specific implementations must not leak into business logic.

### RANI pipeline

1. Authenticate actor and resolve active workspace.
2. Load workspace policy and granted connector capabilities.
3. Classify intent and risk.
4. Retrieve only context permitted for that workspace and user.
5. Generate a structured plan.
6. Validate proposed tool calls against schemas and permissions.
7. Determine approval requirements.
8. Execute eligible actions.
9. Verify provider results.
10. Persist action and audit events.
11. Summarize the outcome.

### Memory scopes

- **User preferences:** scoped to user, with explicit workspace applicability.
- **Workspace knowledge:** business facts, service descriptions, approved policies and tone.
- **Conversation context:** messages and summaries scoped to a conversation.
- **Task state:** short-lived execution context, not permanent memory by default.

Do not train models on private customer messages. Do not use personal workspace memory in a business workspace unless the user explicitly shares a specific item.

## 8. Autonomy and approval policy

### Default action classes

| Class | Examples | Default |
|---|---|---|
| Read | List messages, search conversations | Allowed within granted scopes |
| Analyze | Summarize, classify, extract intent | Allowed |
| Prepare | Draft reply, prepare CRM entry | Allowed; no external side effect |
| Routine write | Add label, create internal reminder | Policy-controlled |
| External communication | Send email or chat message | Approval required by default |
| High impact | Bulk outreach, pricing commitment, deletion, sharing sensitive data | Explicit approval and additional policy checks |
| Prohibited | Bypass platform rules, use stolen credentials, evade rate limits | Block |

Users may create narrow automation rules, such as sending a specific approved acknowledgement to a defined class of inbound messages. Rules need scope, expiry/review, rate limits and a kill switch.

### Approval record

Each approval must bind to:
- exact action type;
- exact connector/account;
- exact recipient or target;
- exact content/payload;
- actor requesting approval;
- expiry time;
- policy version.

If the content or recipient changes after approval, the approval becomes invalid.

## 9. Initial database schema

Core tables:

- `users`
- `organizations`
- `workspaces`
- `workspace_members`
- `connected_accounts`
- `connector_capabilities`
- `contacts`
- `contact_identities`
- `conversations`
- `messages`
- `attachments`
- `ai_sessions`
- `memory_records`
- `action_requests`
- `action_approvals`
- `action_executions`
- `audit_events`

### Required tenancy fields

Workspace-owned tables must include `workspace_id` and have database-level or rigorously enforced application-level isolation. Prefer PostgreSQL Row Level Security for defense in depth once the tenancy model is implemented.

### Key data rules

- Provider message IDs must be unique within their provider/account namespace.
- Webhook event IDs must be deduplicated.
- Outbound sends must use idempotency keys.
- Store provider timestamps and normalized UTC timestamps.
- Keep raw provider payloads only where necessary, access-controlled and subject to retention policy.
- Encrypt connector credentials using a managed key or envelope-encryption approach; never store plaintext tokens.

## 10. Initial API surface

### Authentication and workspace
- `POST /api/v1/auth/...`
- `GET /api/v1/workspaces`
- `POST /api/v1/workspaces`
- `GET /api/v1/workspaces/{workspace_id}`

### Connections
- `GET /api/v1/connections`
- `POST /api/v1/connections/gmail/start`
- `GET /api/v1/connections/gmail/callback`
- `POST /api/v1/connections/telegram`
- `DELETE /api/v1/connections/{connection_id}`
- `GET /api/v1/connections/{connection_id}/capabilities`

### Conversations
- `GET /api/v1/conversations`
- `GET /api/v1/conversations/{conversation_id}`
- `GET /api/v1/conversations/{conversation_id}/messages`

### RANI
- `POST /api/v1/rani/sessions`
- `POST /api/v1/rani/sessions/{session_id}/messages`
- `GET /api/v1/rani/actions`
- `POST /api/v1/rani/actions/{action_id}/approve`
- `POST /api/v1/rani/actions/{action_id}/reject`

### Webhooks
- `POST /api/v1/webhooks/telegram`
- `POST /api/v1/webhooks/gmail` (push notification endpoint; Gmail history sync is a separate process)

All endpoints must authenticate the actor, resolve workspace membership, validate schemas and emit structured logs. Exact OAuth routes and provider scopes are implementation decisions to validate against current provider documentation.

## 11. Repository structure

```text
omni/
  apps/
    web/                    # Next.js application
    api/                    # FastAPI application
  packages/
    contracts/              # Shared API and event schemas
    connector-sdk/          # Connector interfaces and capability types
  services/
    rani/
      providers/
      planner/
      memory/
      policies/
      tools/
    connectors/
      gmail/
      telegram/
    messaging/
    audit/
  infra/
    docker/
    migrations/
  docs/
    PRD.md
    ARCHITECTURE.md
    SECURITY.md
    ADR/
  tests/
    unit/
    integration/
    e2e/
  .env.example
  README.md
```

## 12. Non-functional requirements

- No cross-workspace data leakage.
- No plaintext provider credentials in logs, traces or model prompts.
- All outbound actions are auditable.
- Webhook processing is idempotent.
- Retry only transient failures; do not blindly retry non-idempotent sends.
- Every external action has a timeout and bounded retry policy.
- AI tool calls use strict JSON schemas and server-side validation.
- The app must show connector health and reauthorization status.
- Users can disconnect accounts and request deletion of associated data.
- Use structured logs with sensitive fields redacted.
- Add rate limits per user, workspace, connector and provider.

## 13. MVP acceptance tests

1. A user cannot access another workspace's conversations by changing an ID.
2. Gmail OAuth credentials are never returned to the browser.
3. A revoked Gmail connection stops all subsequent API calls.
4. Invalid Telegram webhook secrets are rejected.
5. Replayed webhook events do not create duplicate messages.
6. RANI cannot call a tool absent from the connector capability manifest.
7. RANI cannot send a message without the required approval.
8. Approval is invalidated if recipient or message content changes.
9. A duplicate action request does not send a duplicate message.
10. Every successful or failed external action creates an audit event.
11. Personal memory is not retrieved in a business workspace by default.
12. Provider errors are shown accurately; the UI never reports success without a confirmed result.

## 14. Delivery plan

### Stage 0 — Foundation
- Repository and development environment.
- FastAPI health endpoint.
- Next.js shell.
- PostgreSQL migrations.
- Workspace and membership model.
- CI, linting and test setup.

### Stage 1 — Messaging
- Telegram bot connection and webhook.
- Gmail OAuth and message retrieval.
- Normalized message schema.
- Unified inbox.

### Stage 2 — RANI
- Provider abstraction.
- OpenAI integration.
- Conversation retrieval.
- Structured plans and tool schemas.
- Draft replies.

### Stage 3 — Controlled execution
- Approval queue.
- Gmail and Telegram send operations.
- Idempotency.
- Audit history.
- Workspace policy controls.

### Stage 4 — Private alpha
- TheRawNoor internal workflow testing.
- Security and isolation tests.
- Error handling and observability.
- Usage and cost measurement.

### Stage 5 — Expansion gate
Only after the alpha is reliable:
- Evaluate WhatsApp Business Cloud API.
- Evaluate Instagram professional messaging API.
- Evaluate Facebook Messenger.
- Reassess Nango, Composio and Pipedream based on actual connector gaps, pricing, data handling and commercial terms.

## 15. Infrastructure evaluation decision

### Current recommendation

Build the core platform and the first two connectors ourselves. This keeps the prototype understandable, minimizes vendor lock-in and avoids assuming a third-party catalog supports the exact messaging operations we need.

Evaluate Nango Cloud for additional integrations because it provides managed auth, tools and triggers. Do not assume its free self-hosted edition includes the full agent tool runtime: its current self-hosting documentation lists important feature restrictions and enterprise requirements.

Use Activepieces or n8n for internal experiments only until commercial embedding and licensing have been reviewed. Do not make either a required runtime dependency for OMNI's customer-facing product.

### Vendor review checklist

Before adopting any connector vendor, verify:
- exact provider and endpoint coverage;
- user-level OAuth and multi-tenant isolation;
- credential storage and deletion;
- data retention and logging;
- pricing per connected user and action;
- rate-limit and retry behavior;
- support for webhooks and incremental sync;
- export/migration path;
- commercial SaaS embedding rights;
- provider-specific review and approval requirements.

## 16. Reference documentation

- Nango agent platform: https://nango.dev/docs/getting-started/intro-to-nango
- Nango pricing: https://nango.dev/pricing
- Nango self-hosting limitations: https://www.nango.dev/docs/guides/platform/self-hosting/self-hosting
- Composio SDK: https://github.com/ComposioHQ/composio
- Pipedream Connect: https://pipedream.com/connect
- Pipedream pricing: https://pipedream.com/pricing?plan=Connect
- Activepieces license: https://www.activepieces.com/docs/about/license
- Activepieces embedding: https://www.activepieces.com/docs/embedding/configure-embedding
- n8n MCP docs: https://docs.n8n.io/advanced-ai/mcp/accessing-n8n-mcp-server/
- Gmail API: https://developers.google.com/gmail/api
- Telegram Bot API: https://core.telegram.org/bots/api
- Model Context Protocol: https://modelcontextprotocol.io/

---

**Engineering rule:** OMNI owns the user experience, workspace/data model, RANI orchestration, permission system and audit history. Providers are replaceable infrastructure behind stable internal contracts.
