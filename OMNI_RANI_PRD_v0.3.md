# OMNI + RANI — Product Requirements v0.3

**Date:** 29 December 2026  
**Status:** Working engineering baseline; not a production release

## Product in plain terms

RANI is a personal and business AI operating companion. It connects the user's authorized applications, understands requests and permitted activity, and carries out useful work through APIs and a controlled device companion. It should be able to talk, listen for a wake phrase where the operating system allows it, remember approved context, suggest improvements, create small tools and workflows, and proactively communicate without becoming intrusive.

RANI is the product identity. OMNI may name internal infrastructure and modules.

## Core product priorities

1. **Connectivity first:** Gmail and Telegram first; WhatsApp Business is a core integration, followed by Instagram professional messaging and Facebook Pages/Messenger. Calendar, files, CRM and other tools follow.
2. **Unified operations:** normalize authorized activity from connected apps so RANI can search, summarize, draft, schedule and execute cross-app tasks.
3. **Agent execution:** plan tasks, validate tools and permissions, execute, verify results and report exceptions.
4. **Hybrid memory:** separate workspace memory from optional user-controlled personal context. A user can use RANI without granting personal-context access.
5. **Adaptive workflows:** detect patterns in authorized business activity, propose automations, and activate only under a matching policy or explicit approval.
6. **Voice and device companion:** Android-first wake-word exploration, followed by iOS-supported voice entry points and desktop companion. No OS permission bypass or hidden recording.
7. **RANI Pulse:** optional, user-configurable proactive conversations, business check-ins and ideas. No engagement manipulation or repeated persuasion after a refusal.

## Integration scope

| Provider | Initial capabilities | Status in v0.5 |
|---|---|---|
| Gmail | OAuth, message list, drafts, send | Implemented; live OAuth not verified |
| Telegram Bot API | Bot validation, webhook, inbound event storage, send | Implemented; live webhook not verified |
| WhatsApp Business Cloud API | Credential validation, webhook intake, text send | Implemented; live Meta setup not verified |
| Instagram professional | Messaging and supported business actions | Planned |
| Facebook Pages/Messenger | Page conversations and supported actions | Planned |

Personal WhatsApp access is not promised through unofficial means. Use official supported APIs and permissions. Provider-specific policies, messaging windows, templates, app review and account eligibility must be respected.

## Agent and policy model

RANI may observe authorized events, detect patterns, explain evidence, propose a workflow, seek authorization, execute and verify. Model output is not authorization. Policies are enforced server-side for every tool call and scheduled run.

Default behaviour: read/analyze/draft within granted scopes; external sends require explicit approval; new integrations, new scopes, production deployment and high-impact actions require explicit approval. Narrow routine automations may be pre-authorized with target, content, rate, time, expiry and revocation constraints.

## Memory and proactive behaviour

Workspace memory is separate from personal memory. Personal information is collected only when voluntarily provided or specifically authorized, is purpose-limited, and is never shared into a workspace without item-specific consent. A declined request is not repeatedly resurfaced. RANI Pulse is optional and adjustable, with quiet hours and mute controls.

## Device and voice constraints

Wake-word behaviour must use supported OS mechanisms and explicit microphone permission. Android can support a more flexible companion depending on OS version, device vendor and background-service rules. iOS does not permit third-party apps to freely replace Siri or continuously listen in the background; use App Intents, Shortcuts and supported voice entry points. Desktop computer interaction must be capability-scoped, visible, revocable and least-privileged.

## v0.5 engineering state

Gmail OAuth, Gmail message listing/drafts/send, Telegram bot connect/webhook/send, WhatsApp Business credential validation/webhook/text send, encrypted credential storage, workspace scoping, disconnect, inbound-event deduplication and migrations are implemented in the source package. Sixteen automated tests pass and the SQLite migration chain succeeds. Live provider calls remain unverified because no real provider credentials or public webhook deployment are configured.

## Next gates

1. Replace development API-key/actor headers with real authentication and secure sessions.
2. Add durable action approval records bound to exact payload, recipient, account, actor, expiry and policy version; add idempotent send ledger.
3. Normalize inbound events into conversations/messages and build unified inbox UI.
4. Verify live Gmail, Telegram and WhatsApp Business connections using test accounts and public HTTPS webhooks.
5. Add Instagram/Facebook official integrations.
6. Add RANI planner and tool execution; then schedules, adaptive learning, Pulse and device/voice companion.

## Non-goals and prohibitions

No unofficial private inbox scraping, hidden microphone capture, permission laundering, self-granted scopes, arbitrary unrestricted shell access, silent production deployments, or claims of provider success without verified responses.
