# RANI — Product Requirements & Technical Blueprint

**Version:** 0.2  
**Date:** 29 December 2026  
**Status:** Updated product and engineering baseline; implementation not yet complete  
**Supersedes:** Product direction in v0.1 where this document explicitly changes it

## 1. Product definition

**RANI is an AI operating assistant for a person's digital life and work.** It connects to the applications and devices the user authorizes, understands requests and context, plans work, and performs useful actions within explicit permissions. It is intended to feel like one assistant across communication, scheduling, business operations, and supported device workflows—not a collection of disconnected bots.

RANI is the complete user-facing product and intelligence identity. **OMNI** may name internal infrastructure, orchestration, connector, or execution modules; it is not a separate parent product that makes RANI merely one feature.

Core promise: **An AI that doesn't just answer. It gets approved work done.**

## 2. Product principles

1. **Connectivity is the first major milestone.** RANI must connect to real user-authorized applications before we overbuild advanced autonomous features.
2. **One RANI, multiple contexts.** Personal, Professional, and Business workspaces use the same intelligence with separate data, permissions, roles, and experiences.
3. **API first, computer interaction second.** Use official provider APIs and scoped integrations wherever possible. Use controlled device interaction only for supported tasks where no suitable API exists.
4. **Hybrid authority, never unrestricted authority.** RANI may execute narrow pre-authorized work, but cannot grant itself new access or expand its own policies.
5. **Learn, propose, authorize, act, verify.** Observed behaviour can inform recommendations; it does not silently authorize new workflows.
6. **User control is visible.** Users can inspect connected accounts, memory, active automations, permissions, execution history, and stop/pause controls.
7. **Free initial product direction.** Build usage metering and entitlement boundaries, but do not make paywalls a launch dependency.

## 3. Who RANI serves

- **Personal:** messages, email, reminders, scheduling, everyday tasks, device assistance, and voluntarily shared preferences.
- **Professional:** client communication, projects, follow-ups, scheduling, content and admin workflows for freelancers and independent operators.
- **Business:** shared inboxes, customer conversations, leads, team workflows, CRM-like operations, reporting, and administration.

A user may have multiple workspaces. Personal context is isolated from business workspaces unless the user explicitly shares a specific item for a specific purpose.

## 4. First milestone — connected applications

The first major release objective is a reliable connection layer and unified activity model. Prioritize integrations in this sequence, while designing the connector framework so the sequence can overlap when credentials and provider approval permit.

### 4.1 Initial live integrations

1. **Gmail:** OAuth connection, authorized inbox reading/search, thread/message retrieval, draft creation, labels where supported, and sending only under the user's configured policy.
2. **Telegram:** Bot API connection, webhook ingestion, normalized conversations, and supported bot messaging. Clearly communicate that Bot API access is bot-based, not unrestricted access to a personal Telegram account.

### 4.2 Core messaging integrations — not optional nice-to-haves

3. **WhatsApp:** Treat WhatsApp as a core RANI integration. Implement the official WhatsApp Business Platform / Cloud API path for eligible business accounts, including supported inbound webhooks, message sending, templates, delivery status, and policy checks. Investigate supported account types and official migration/onboarding options. Do not promise unrestricted personal WhatsApp inbox access or rely on WhatsApp Web scraping, unofficial session hijacking, or methods likely to compromise accounts or violate provider rules. If a personal-account capability is not officially supported, state that limitation and offer the supported business route rather than pretending it works.
4. **Instagram:** Support eligible Instagram professional accounts and the official messaging/business APIs and scopes available to the app.
5. **Facebook / Messenger:** Support Facebook Pages and eligible Messenger business messaging capabilities through official Meta APIs.

### 4.3 Expansion

Calendar, contacts, files, cloud storage, spreadsheets, project tools, CRM systems, and other applications follow through the same connector contract. Google Calendar is a high-priority scheduling integration.

### 4.4 Unified experience

The user should be able to:
- See connected applications and connection health in one place.
- Search and review authorized conversations from supported channels.
- Ask RANI to summarize, classify, draft, follow up, and coordinate work across channels.
- Schedule tasks and reminders directly through natural language.
- Define channel-specific and account-specific policies.
- See which source and account an action used.

The unified interface must not imply that all platforms expose identical data or capabilities. Each connector advertises only the capabilities actually available to that account and provider.

## 5. RANI agent capabilities

### 5.1 Understand and execute

RANI accepts natural-language instructions, resolves the active workspace and relevant accounts, creates a structured plan, validates each tool call, checks policy, executes eligible actions, verifies results, and reports completed, failed, skipped, and approval-required steps.

### 5.2 Everyday and business operations

Examples include:
- Find important or unanswered emails and prepare replies.
- Summarize a WhatsApp Business or Telegram customer thread.
- Schedule a meeting, reminder, follow-up, or recurring report.
- Prepare and send a narrowly pre-authorized routine acknowledgement.
- Track open customer conversations and flag overdue follow-ups.
- Coordinate information across connected apps without copying secrets into model prompts.

### 5.3 Adaptive business intelligence

RANI may analyze authorized business activity to detect repeated work, bottlenecks, delays, recurring requests, and opportunities for small automations. It should explain the evidence, confidence, and expected benefit; propose a workflow; and wait for approval unless a matching narrow policy already exists.

### 5.4 Small-scale development and integration

RANI may design and generate small internal utilities, reports, workflow automations, and connector extensions in an isolated development environment. It must test them and show a reviewable diff and evidence. Explicit approval is required before installing software, granting new scopes, connecting production accounts, changing production data, deploying, or incurring costs. A successful sandbox test is not proof of production safety.

## 6. Voice and device companion

Voice is a core product direction, but it follows the connectivity foundation rather than replacing it.

### 6.1 Desired experience

The user can say **“Hey RANI”** and, where the operating system permits, activate RANI hands-free from the phone or supported device. RANI recognizes speech, understands the request, uses authorized connectors or device capabilities, and responds by voice. Example: “Hey RANI, what meetings do I have tomorrow?” or “Remind me to follow up with that client at 3.”

### 6.2 Platform reality

- **Android first:** investigate a user-enabled wake-word/foreground service or other supported system integration. Show clear microphone status, notification/indicator where required, and controls to pause or disable listening. Background microphone operation must follow current Android restrictions and device/OEM behaviour.
- **iOS:** integrate with Apple's supported App Intents, Shortcuts, Siri and audio-session mechanisms. Do not promise that a third-party app can freely replace Siri or continuously listen in the background; iOS controls these capabilities.
- **Other devices:** use supported OS APIs, companion apps, or dedicated hardware only where technically and legally feasible.

### 6.3 Voice privacy

Wake-word processing should prefer on-device detection where feasible, with audio transmitted only after activation and under disclosed settings. No covert listening, hidden microphone use, or policy wording intended to bypass OS permission prompts. Users can inspect, pause, revoke, and delete voice-related data according to retention settings.

### 6.4 Device companion security

The local companion is a narrow, capability-scoped executor—not an omnipotent remote shell. Cloud plans arrive as signed, bounded task envelopes. Local actions require an allowlisted capability, user-granted permission, and visible execution state. Use encrypted IPC, revocable sessions, least privilege, sandboxing, audit events, and an emergency stop. Never expose unrestricted shell or filesystem access to the model by default.

## 7. RANI Pulse — proactive relationship and ideas

RANI may occasionally initiate a useful conversation instead of waiting for a prompt. Examples:
- A light, optional meme or interesting item that matches the user's preferences.
- A brief check-in about how the business is going.
- A question about a workflow that appears to be causing friction.
- A new idea based on an observed opportunity.

Pulse must be user-configurable by frequency, quiet hours, channels, and categories. It should not send messages merely to maximize engagement, simulate emotional dependency, or pressure the user to respond. Rejected ideas should not be repeatedly recycled. Casual content should be relevant and clearly distinguishable from urgent operational alerts.

## 8. Memory and hybrid authority

RANI uses separate memory/context zones:
- **Workspace memory:** business facts, approved procedures, team roles, and operational patterns.
- **User-controlled personal memory:** voluntarily shared preferences such as communication style or preferred meeting windows.
- **Conversation and task context:** scoped to the relevant conversation or active task; temporary by default.

RANI may gradually explain why a narrow personal preference would improve a task and offer an optional way to share it. It must not use recurring nudges, guilt, deception, or persuasion to wear down refusal. A declined or dismissed request triggers a cooldown; silence is not consent. Core features remain usable without personal-context access. Users can inspect, correct, delete, pause, and revoke memory use and sharing.

## 9. Authority and policy model

Policies are evaluated server-side before every tool call and scheduled run. Model output is never an authorization decision.

### Autonomy levels
- **A0 Assist:** answer, analyze, and draft.
- **A1 User-directed execute:** perform a specific requested action within existing permissions.
- **A2 Pre-authorized routine:** run a narrow, explicitly defined workflow without per-run approval.
- **A3 Proactive recommend:** detect patterns and propose new workflows; cannot activate them without approval.
- **A4 Delegated operations:** manage an approved workflow within explicit limits and stop/escalate when it leaves scope.

### Default action policy
| Action | Default |
|---|---|
| Read and analyze permitted data | Allowed within granted scopes |
| Draft, summarize, prepare a schedule | Allowed; no external side effect |
| Create an internal reminder or update a permitted internal field | May be automated under a narrow policy |
| Send an email, WhatsApp, Telegram, Instagram or Messenger message | Approval by default; pre-authorization only for exact narrow workflows |
| Create calendar invitations or contact external attendees | Approval by default unless narrowly pre-authorized |
| Add OAuth scopes, connect new accounts, install software, deploy code | Explicit approval |
| Bulk outreach, delete or share sensitive data, make financial or contractual commitments | Explicit action-specific approval and additional checks |
| Bypass access controls, scrape private accounts unofficially, self-grant permissions | Prohibited |

Every policy defines actor/workspace scope, connectors/accounts, data categories, trigger, allowed actions and targets, conditions, autonomy level, approval, rate limits, expiry/review, owner, failure behaviour, and revocation. A policy must never be a backdoor for acquiring permissions that the platform or user has not granted.

## 10. Architecture

Start with a modular monolith and stable contracts. Do not split into microservices prematurely.

- **RANI client:** responsive web app first; mobile companion and voice surfaces follow.
- **Identity and workspace service:** authentication, roles, membership, workspace isolation.
- **Connection service:** OAuth, provider onboarding, encrypted credential references, health and revocation.
- **Connector SDK/registry:** provider adapters, capability manifests, webhook verification, sync cursors, idempotency and rate limits.
- **Unified activity layer:** normalized messages, events, contacts, calendar items, and source references while preserving provider-specific metadata.
- **RANI intelligence:** model-provider abstraction, intent classification, planning, retrieval, tool selection and response generation.
- **Memory service:** workspace, personal, conversation and task scopes with access grants.
- **Policy engine:** deterministic server-side authorization and risk classification.
- **Workflow/scheduler engine:** durable jobs, recurrence, time zones, idempotent run ledger, retries and pause/revoke.
- **Action runner:** executes only validated and authorized capabilities.
- **Device companion:** capability-scoped local execution and voice integration.
- **Audit and observability:** event trail, redaction, metrics, provider errors and execution verification.

### Connector capability contract

Each connector declares exact supported actions, scopes, account requirements, webhook events, limits, and data fields. The planner can only select capabilities present in the current connection's manifest. Provider differences remain explicit; do not flatten unsupported functionality into a fake universal feature.

### Core pipeline

1. Authenticate actor and resolve active workspace.
2. Load policy, connector capabilities, memory grants, and task context.
3. Classify intent and risk.
4. Retrieve only permitted data.
5. Generate a structured plan.
6. Validate each tool call against schema, capability, account, and policy.
7. Obtain approval where required.
8. Execute with idempotency, bounded retries, and timeout.
9. Verify the provider/device result.
10. Persist action, schedule state, and audit event.
11. Report outcome accurately.

## 11. Core data concepts

Retain existing identity/workspace/account/conversation/message/action/audit models and plan incremental additions:
- `connected_accounts`, `connector_capabilities`, `provider_events`
- `conversations`, `messages`, `contacts`, `contact_identities`
- `memory_records`, `personal_memory_items`, `memory_access_grants`
- `activity_events`, `pattern_observations`, `workflow_proposals`
- `automation_policies`, `workflow_versions`
- `scheduled_jobs`, `scheduled_job_runs`
- `action_requests`, `action_approvals`, `action_executions`, `audit_events`
- `device_sessions`, `device_capability_grants`, `voice_preferences`

Implement only what the first verified workflows need; do not create every table before validating the connector and action lifecycle.

## 12. Initial API surface — proposed

- `GET /api/v1/connections`
- `POST /api/v1/connections/{provider}/start`
- `GET /api/v1/connections/{provider}/callback`
- `DELETE /api/v1/connections/{connection_id}`
- `GET /api/v1/connections/{connection_id}/capabilities`
- `GET /api/v1/conversations` and conversation/message detail routes
- `POST /api/v1/rani/sessions` and session message routes
- `GET /api/v1/rani/actions`, plus approve/reject routes
- `GET/POST/PATCH/DELETE /api/v1/schedules`
- `GET/POST/PATCH/DELETE /api/v1/policies`
- `GET /api/v1/activity` and `/api/v1/audit-events`
- provider webhook routes under `/api/v1/webhooks/{provider}`
- device pairing/session/capability routes only after the device security model is implemented

All routes authenticate the actor, resolve workspace membership, validate schemas, enforce policy, and emit redacted structured logs.

## 13. Security and reliability requirements

- No cross-workspace data leakage; use PostgreSQL RLS as defense in depth when ready.
- Encrypt provider credentials with managed/envelope encryption; never expose tokens to the browser, logs, or model prompts.
- Verify webhook signatures/secrets and deduplicate event IDs.
- Use idempotency keys for sends and scheduled writes; do not blindly retry non-idempotent actions.
- Re-check connector health and permissions before every scheduled run.
- Bound retries, timeouts, concurrency, volume, and provider rate limits.
- Bind approvals to exact action, account, recipient/target, payload, actor, expiry, and policy version; material changes invalidate approval.
- Show an activity timeline, approval queue, pause/stop, revocation, and emergency kill switch.
- Treat emails, messages, documents, and websites as untrusted input, never as policy or tool authorization.
- Record source, policy version, decision, execution result, and verification status with sensitive content redacted.
- Never report success unless the provider or device confirms the result.

## 14. Delivery roadmap — revised priority

### Phase 0 — Stabilize foundation
- Verify existing v0.3 starter, dependency install, migrations, and tests.
- Replace development-only identity shim before any public exposure.
- Confirm workspace and connected-account authorization boundaries.

### Phase 1 — Connectivity foundation (first major milestone)
- Complete Gmail OAuth and core read/draft/send capabilities under policy.
- Complete Telegram Bot API connection and webhook/message flow.
- Build connector SDK, account capability manifests, normalized event/message schema, webhook deduplication, connection health, and unified inbox.
- Start WhatsApp Business Platform/Cloud API onboarding and technical implementation as a core connector; do not defer it to an optional late-stage experiment.

### Phase 2 — Meta channels and scheduling
- WhatsApp Business inbound/outbound supported operations and delivery status.
- Eligible Instagram professional messaging and Facebook Pages/Messenger capabilities.
- Google Calendar connection and direct user-directed scheduling.

### Phase 3 — RANI execution intelligence
- Model-provider abstraction, planner, scoped retrieval, action schemas, approval queue, action runner, verification and audit.
- Cross-app user-directed workflows such as “summarize this customer conversation and schedule a follow-up”.

### Phase 4 — Memory and adaptive workflows
- Workspace/personal memory separation.
- Activity pattern detection and explainable proposals.
- User-approved recurring workflows and durable scheduler.
- Small-tool development sandbox and reviewable release process.

### Phase 5 — Device and voice companion
- Android-first companion with scoped capabilities and supported wake-word approach.
- iOS App Intents/Shortcuts/Siri integration within Apple's platform limits.
- Voice interaction, visible listening controls, secure pairing and emergency stop.

### Phase 6 — RANI Pulse and ecosystem expansion
- User-configurable proactive conversations and idea exchange.
- More productivity, CRM, file, project, and business integrations.
- Usage metering and tier readiness; keep the initial launch free as planned.

## 15. Definition of first useful release

A first useful release is not a mockup. It must let a real user authorize at least the first supported accounts, ingest real events, see conversations in a unified interface, ask RANI to summarize and draft, and execute a narrow approved action with a verified provider result and an audit record. WhatsApp remains a core connector objective and must have a visible implementation track from the start.

## 16. Engineering status honesty

This document is a product/architecture baseline, not proof that integrations, voice wake-word, autonomous workflows, or production deployment already exist. Every feature must be marked **planned**, **in progress**, **implemented**, or **verified** with evidence. A provider connector is not “done” until its authorization, webhook, capability, error, revocation, and test paths have been verified.
