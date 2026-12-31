# OMNI / RANI — engineering starter

This repository contains the first backend foundation for OMNI, with RANI's connector registry and fail-closed action policy.

## Run locally

1. Copy `.env.example` to `.env` and change `API_KEY`.
2. Start infrastructure: `docker compose up -d`.
3. In `apps/api`, create a virtual environment and install: `pip install -e '.[dev]'  # add [postgres] when using PostgreSQL`.
4. Start API: `uvicorn app.main:app --reload`.
5. Run tests: `pytest`.

API:
- `GET /health` — health check.
- `GET /v1/connectors` — registered connector capabilities (requires `X-API-Key`).
- `POST /v1/actions/check` — policy check before a tool can execute (requires `X-API-Key`).

## Latest implementation — v0.68

Added an isolated PostgreSQL 16 Compose test service and a one-command runner that applies Alembic migrations and executes the real two-worker webhook claim test. The full API + web suite remains 175 passed, 1 skipped in this environment because Docker/PostgreSQL/psycopg and a test database URL are unavailable here. The actual PostgreSQL concurrency test is therefore still not verified. See `docs/IMPLEMENTATION_STATUS_v0.68.md` and `docs/POSTGRES_CONCURRENCY_TEST.md`.

## Previous implementation — v0.65

Webhook queue claims carry per-claim UUID ownership tokens. Completion and retry/dead-letter updates are conditional on the same active token, fencing off stale workers after a lease is reclaimed. See `docs/IMPLEMENTATION_STATUS_v0.65.md`.

## Previous implementation — v0.64

Added partial indexes for pending webhook availability and stale processing leases, with Alembic migration `0014_webhook_claim_indexes`.

## Previous implementation — v0.60

The worker discovers expired processing leases after restart and stores exception type names rather than exception messages in retry records. See `docs/IMPLEMENTATION_STATUS_v0.60.md`.

## Previous implementation — v0.52

Production PostgreSQL URLs are parsed and validated for host, database, dedicated username and strong non-default password. See `docs/IMPLEMENTATION_STATUS_v0.52.md`.

## Previous implementation — v0.46

Webhook-worker cycles isolate failures per workspace so one tenant's processing issue does not starve unrelated workspaces. Integration Health distinguishes healthy, degraded and fully failed cycles and reports a safe workspace-failure count. See `docs/IMPLEMENTATION_STATUS_v0.46.md` for verification and limitations.

## Previous implementation — v0.45

RANI now supports graceful webhook-worker shutdown, workspace-scoped queue-age telemetry, unified inbox message search with provider filtering, and Gmail attachment selection in the approval-backed reply composer (up to five supported files / 5 MB total). Attachment payloads are revalidated by the API; sending still requires approval and a separate execution step. See `docs/IMPLEMENTATION_STATUS_v0.45.md` for verification and limitations.

## Previous implementation — v0.44

Worker cycle telemetry now records healthy/failed state, consecutive failures, cumulative processed counts and safe error type information. See `docs/IMPLEMENTATION_STATUS_v0.44.md`.

## Latest implementation — v0.43

RANI now supports explicit live credential checks for Gmail, Telegram, WhatsApp Business, Facebook Messenger and linked Instagram accounts. Checks are owner/admin restricted, workspace-scoped, audited and exposed through the Integration Health interface. They distinguish rejected credentials from transient provider failures without exposing secrets. See `docs/IMPLEMENTATION_STATUS_v0.43.md` for verification and limitations.

## Previous implementation — v0.41

RANI includes a workspace-scoped notification centre with per-user read state and category preferences. Approval requests/decisions, send outcomes, dead-letter webhook events and account disconnects create in-app notifications. The web UI includes notification history, unread counts, mark-read controls and preference switches. See `docs/IMPLEMENTATION_STATUS_v0.41.md` for verification and limitations.

## Important current limitations

This is an evolving engineering foundation, not a deployed connected product. Connector code, durable database models, revocable sessions, encrypted Personal Agent profiles, and approval persistence are present, but external provider credentials, production identity-provider login, deployment, and end-to-end live provider verification are not complete. The API-key guard is a server-to-server bridge credential, not user authentication. No live provider delivery is claimed.


## Database foundation (v0.3)

The API now has SQLAlchemy models and an Alembic migration for users, workspaces,
workspace memberships, connected-account metadata, and audit events.

Apply the initial migration after PostgreSQL is running:
`cd apps/api && alembic upgrade head`

Workspace routes require the server-side API key and an authenticated user session (bearer token, server-forwarded session header, or HttpOnly session cookie).
- `GET /v1/workspaces`
- `GET /v1/workspaces/{workspace_id}/connected-accounts`

`X-Actor-ID` remains a development-only fallback and must be disabled in production. Opaque session tokens are stored as hashes and can be revoked. The browser cookie foundation does not itself perform identity verification: an OIDC or equivalent trusted login callback is still required before a session can be issued. OAuth tokens must live in encrypted credential storage; secret material is never returned by the API.

## First live connector layer (v0.4)

The API now includes provider adapters and workspace-scoped connection routes for:

- **Gmail:** OAuth start/callback, mailbox message listing, draft creation, sending, and refresh-token handling.
- **Telegram:** validate a bot token, register a webhook, persist deduplicated inbound updates, and send messages.
- **WhatsApp Business:** validate a Cloud API phone-number ID/token, receive verified webhook events, and send text messages.

### Configure local secrets

Generate a Fernet key and put it in `CREDENTIAL_ENCRYPTION_KEY`:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Set a long random `APP_SECRET`, `API_KEY`, and `WEBHOOK_VERIFY_TOKEN`. Configure Google OAuth credentials and an exact redirect URI. For Telegram and WhatsApp webhooks, `PUBLIC_BASE_URL` must be a publicly reachable HTTPS address. Set `WHATSAPP_APP_SECRET` so incoming Meta webhook signatures are verified. Do not use the development defaults in a deployed environment.

### Connection endpoints

Provider and workspace API routes require the server-side `X-API-Key` plus a valid user session. `X-Actor-ID` is only a development fallback; webhook and health routes have their own verification rules.

- `GET /v1/connections?workspace_id=...`
- `GET /v1/connections/gmail/start?workspace_id=...` → Google authorization URL
- `GET /v1/connections/gmail/callback` → OAuth callback
- `POST /v1/connections/telegram` with `{workspace_id, bot_token, label?}`
- `POST /v1/connections/whatsapp` with `{workspace_id, phone_number_id, access_token, label?}`
- `GET /v1/connections/{id}/gmail/messages?workspace_id=...`
- `POST /v1/connections/{id}/gmail/sync?workspace_id=...` — initial bounded backfill, then incremental Gmail History API sync into the unified inbox.
- `POST /v1/connections/{id}/gmail/drafts?workspace_id=...`
- `POST /v1/connections/{id}/gmail/send?workspace_id=...`
- `POST /v1/connections/{id}/telegram/send?workspace_id=...`
- `POST /v1/connections/{id}/whatsapp/send?workspace_id=...`
- `GET /v1/connections/{id}/events?workspace_id=...`
- `GET /v1/connections/conversations?workspace_id=...`
- `GET /v1/connections/conversations/{conversation_id}/messages?workspace_id=...`
- `POST /v1/connections/process-pending?workspace_id=...`
- `DELETE /v1/connections/{id}?workspace_id=...`

Outbound sends require owner/admin membership and `X-RANI-Confirmed: true` as an explicit single-action confirmation. This is a development safeguard, not a replacement for the durable approval service planned for production. Never expose this API with the current API-key + actor-header identity shim.

### Migrations and tests

Run `alembic upgrade head` from `apps/api` before using PostgreSQL. Migrations 0002–0005 add encrypted provider credential storage, inbound webhook events, normalized conversations/messages, and durable action approvals. Run `pytest` from `apps/api`.

### Honest limitations

Provider credentials and outbound operations are implemented, but live provider testing requires real OAuth credentials, bot tokens, a Meta Business account, public HTTPS webhook hosting, and provider-side configuration. Telegram and WhatsApp inbound webhooks now feed a workspace-scoped unified conversation/message model. Gmail sync performs a bounded initial backfill and then uses the Gmail History API cursor for incremental message-added ingestion; all three channels feed the same conversation list and message timeline. Provider message IDs are deduplicated. Full Gmail pagination/attachments, full Telegram history, media, WhatsApp template messages, outbound Instagram/Facebook messaging, the separate Instagram Login API path, production authentication, provider-side idempotency/reconciliation, and production deployment remain outstanding. The current WhatsApp text-send operation is subject to Meta's messaging-window/template rules.


Current engineering status: see `docs/IMPLEMENTATION_STATUS_v0.30.md`.


## Payload-bound action approvals (v0.8)

Outbound actions can now be represented as durable approvals bound to one connected account, provider action, exact payload hash, requesting actor, and expiry. Workspace owners/admins decide and execute approvals. A repeated execution of the same completed approval returns its recorded provider result rather than sending again. Provider failures with uncertain delivery are marked ambiguous and are not automatically retried.

- `POST /v1/approvals` — create a pending approval (`gmail_send`, `telegram_send`, or `whatsapp_send`).
- `GET /v1/approvals?workspace_id=...&status=pending` — list approvals.
- `POST /v1/approvals/{id}/decision?workspace_id=...&decision=approve|reject` — decide.
- `POST /v1/approvals/{id}/execute?workspace_id=...` — execute the exact approved payload.

The older direct-send routes remain for development compatibility and must be disabled or removed before production. See `docs/IMPLEMENTATION_STATUS_v0.8.md` for limitations and security gates.

## Current web app, sessions, and sign-in

The Next.js app provides the RANI workspace UI, a server-side API bridge, a login entry point, workspace discovery/selection, and an HttpOnly browser session cookie. The browser does not receive the API bridge key. Session-cookie exchange and logout require an exact same-origin `Origin` header; missing or foreign origins are rejected. The OIDC callback uses a short-lived, one-time state transaction, browser binding, PKCE, verified token claims, and a same-origin POST handoff to the web tier.

### Environment variables

The checked-in `.env.example` and `docker-compose.yml` are the source of truth for local variable names:

- Root/API: `API_KEY`, `APP_SECRET`, `ALLOW_DEV_ACTOR_HEADER`, `DATABASE_URL` (Compose builds this from the PostgreSQL variables), `CREDENTIAL_ENCRYPTION_KEY`, `PUBLIC_BASE_URL`, and `WEB_BASE_URL`.
- Optional OIDC: `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET`, and `OIDC_REDIRECT_URI`. These are the actual API environment names; do not add a `RANI_` prefix. Register the exact API callback URL ending in `/v1/auth/oidc/callback` with the identity provider.
- Web server: `RANI_API_BASE_URL`, `RANI_API_KEY`, and `RANI_API_PUBLIC_URL` (see `apps/web/.env.example`). These must remain server-side and must never use a `NEXT_PUBLIC_` prefix.
- Gmail: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_REDIRECT_URI`.
- Webhooks: `WEBHOOK_VERIFY_TOKEN` and, for WhatsApp signature verification, `WHATSAPP_APP_SECRET`.

OIDC is disabled until all required provider credentials are configured. No identity provider is preconfigured and no live sign-in is claimed. The `ALLOW_DEV_ACTOR_HEADER` option is for local development only and must be `false` in production. Use unique secrets and a valid Fernet key for deployed environments.

The workspace UI may show sample/preview content when the API is unavailable; preview content is not live account data. A successful frontend build, Docker build, deployment, and live provider sign-in still need to be verified in the target environment.

## v0.26 — runnable Docker stack

A full local stack is now defined for PostgreSQL, Redis, the FastAPI service, and the Next.js web app. The API container applies Alembic migrations before starting. The web container uses Next.js standalone output and a multi-stage production image.

1. Install Docker Desktop (with Compose).
2. Copy `.env.example` to `.env` and replace the development secrets.
3. Run `docker compose up --build` from the repository root.
4. Open `http://localhost:3000` for RANI and `http://localhost:8000/health` for the API health check.

The Docker build must download Python/npm dependencies and base images. If the machine has no registry/network access, the build will stop until connectivity or preloaded images/dependencies are available. OIDC remains disabled until a real provider is configured. This is a local development stack, not a production deployment; do not expose it publicly with development secrets or the development actor-header fallback.

For a local API-only test without Docker, install `apps/api` with `pip install -e '.[dev,postgres]'`, apply migrations from `apps/api` using `alembic upgrade head`, then run `uvicorn app.main:app --reload`.


## Workspace activity timeline (v0.30)

`GET /v1/connections/activity?workspace_id=...` returns a bounded, workspace-member-scoped audit timeline. The browser Activity page reads it through a server-side proxy; API credentials are not exposed to the browser. The endpoint returns audit metadata only, not provider secrets, raw webhook payloads or message bodies. The UI clearly distinguishes live, preview, unavailable and empty states.

## v0.32 — Meta OAuth and inbound messaging

RANI now supports official Meta Facebook Login OAuth for managed Facebook Pages and linked Instagram professional accounts, including one-time workspace-bound OAuth state, encrypted Page-token storage, account discovery, webhook signature verification and normalized inbound message ingestion. OAuth callbacks and provider webhooks are publicly reachable but protected by their respective state/signature checks. Outbound Facebook/Instagram messaging is not yet implemented.

See `docs/PROVIDER_SETUP_v0.32.md` for Meta app configuration, requested permissions, webhook subscriptions and App Review requirements.

## v0.31 — provider connection workspace

The Connections page now has authenticated server-side flows for single-use Google and Meta OAuth initiation, Telegram bot validation/webhook registration, WhatsApp Business credential validation, account listing, Gmail sync, and disconnect. Provider credentials are forwarded only by same-origin server routes and stored encrypted by the API. Gmail's OAuth callback returns the user to the RANI workspace after successful authorization.

See `docs/PROVIDER_SETUP_v0.31.md` for exact provider setup requirements, callback/webhook URLs, security guidance, and the current Instagram/Facebook implementation boundary. Instagram and Facebook Page integrations remain intentionally disabled until their official Meta OAuth, permissions, webhook and review work is complete.


### v0.33 — approval-gated Meta replies

Facebook Page Messenger and linked Instagram professional accounts can now send text replies through durable approvals. RANI validates the conversation/account binding, enforces the 24-hour response window, and persists successful outbound messages in the unified conversation timeline. See `docs/IMPLEMENTATION_STATUS_v0.32.md` and `docs/PROVIDER_SETUP_v0.32.md`.

### v0.34 — inbox reply approvals

The live inbox can now create durable approval requests for text replies on Telegram, WhatsApp Business, Facebook Messenger and Instagram messaging conversations. Owners/admins can approve or reject requests, then separately execute an approved action after explicit confirmation. All browser mutations use same-origin server routes; backend membership and role checks remain authoritative. See `docs/IMPLEMENTATION_STATUS_v0.34.md`.

## v0.35 update

The live inbox composer now supports Gmail reply-to-approval requests with an explicit required subject, exact conversation recipient, and the existing separate approval/execution workflow. See `docs/IMPLEMENTATION_STATUS_v0.35.md`.

## v0.36 update

Gmail inbox replies now preserve and use the original Gmail thread ID and actual RFC `Message-ID`, `In-Reply-To`, and `References` headers. The API derives reply context from the selected workspace/account-scoped conversation and stores it inside the immutable approval payload; execution sends a threaded Gmail message. Replies fail closed when verified source headers are missing. See `docs/IMPLEMENTATION_STATUS_v0.36.md` for verification and remaining limitations.

## v0.37–v0.39 updates

- **v0.37:** Gmail approval payloads support up to five validated attachments (5 MB total), with filename sanitization, content checks for supported binary types, UTF-8 validation for text, and MIME construction at send time.
- **v0.38:** Workspace-scoped unified message search is available over messages already synchronized into RANI, with provider/account filters and bounded queries. It is not a live remote search against every provider.
- **v0.39:** Durable approvals now track queued, sending, sent, failed and uncertain delivery states, state timestamps and provider message IDs where returned. The Approvals UI surfaces delivery state. `sent` records provider acceptance, not recipient read/delivery confirmation.

See `docs/IMPLEMENTATION_STATUS_v0.39.md` for verification and limitations.

## v0.40 — durable webhook processing

Inbound Meta, WhatsApp Business, and Telegram webhook events are now durably queued before acknowledgement. A dedicated worker normalizes events asynchronously, retries transient failures with bounded exponential backoff, reclaims stale processing leases, and moves repeatedly failing events to a dead-letter state. Workspace-scoped queue health is available at `GET /v1/connections/webhook-queue?workspace_id=...`; run `POST /v1/connections/process-pending?workspace_id=...` for controlled manual recovery. Docker Compose includes a restartable `webhook-worker` service. See `docs/IMPLEMENTATION_STATUS_v0.40.md` for verification and limitations.


## v0.41 — notification centre

The API provides list, mark-one-read, mark-all-read, and per-user preference endpoints under `/v1/notifications`. Notifications are isolated by workspace and recipient, deduplicated, and omit raw webhook payloads and credentials. The web app exposes a Notifications section with unread count and category controls. Push/mobile alerts and scheduled proactive connection-health monitoring are not included yet.

## v0.42 — integration health and recovery

The Connections workspace now includes an integration-health view for locally detectable credential status, webhook queue counts, worker heartbeats and dead-letter events. `GET /v1/connections/health?workspace_id=...` returns workspace-scoped metadata without credentials or raw webhook payloads. The webhook worker records durable instance heartbeats. Workspace owners/admins can manually requeue a dead-letter event with `POST /v1/connections/webhook-queue/{event_id}/requeue?workspace_id=...`; the action is audited and returns the event to the normal bounded retry policy. Browser access uses same-origin server-side proxies. Provider connection health for Telegram, WhatsApp and Meta is based on locally stored state rather than active provider probes; Gmail expiry is checked from its stored token expiry timestamp. See `docs/IMPLEMENTATION_STATUS_v0.42.md` for verification and limitations.

## v0.44 — webhook worker supervision telemetry

The webhook worker now records per-cycle start/finish times, success/failure state, consecutive failures, cumulative processed count and the last cycle's processed count. Error telemetry stores only exception type names, never exception messages or webhook content. The Integration Health endpoint distinguishes stale workers from live-but-degraded workers, and the Connections UI displays the safe cycle telemetry. Docker restart policy remains configured, but Docker runtime/restart behaviour has not been tested here. See `docs/IMPLEMENTATION_STATUS_v0.44.md`.
## v0.47 — Telegram inbound end-to-end harness
- Added an integration test covering authenticated webhook ingress, durable queue storage, duplicate-delivery idempotency, real worker processing, unified conversation creation and inbox timeline visibility.
- Full API and web suite: 127 passed.
- Provider delivery and production runtime remain unverified.

## v0.50 — approval security and execution recovery tests

Added regression coverage for cross-workspace approval isolation, owner/admin-only approval decisions and execution, and ambiguous provider timeouts that must not be blindly retried. Full API and web test suite: 130 passed. Provider calls remain mocked; production runtime and live provider delivery are not claimed. See `docs/IMPLEMENTATION_STATUS_v0.50.md`.


## v0.51 production sign-in gate

Production mode now requires complete HTTPS OpenID Connect configuration. See `docs/IMPLEMENTATION_STATUS_v0.51.md` for verification and remaining launch blockers.

## v0.52 — production database credential guard

Production configuration now rejects incomplete PostgreSQL URLs, missing database credentials, known development passwords, and passwords shorter than 24 characters. Full API and web regression suite: 137 passed. The migration graph contains 13 revisions with a single head. Docker runtime, PostgreSQL runtime migrations, frontend production build, live OIDC, and live provider delivery remain unverified. See `docs/IMPLEMENTATION_STATUS_v0.52.md`.

## v0.55 — strict OIDC browser handoff parsing

The OIDC browser handoff now rejects duplicate or unexpected form fields and uses strict UTF-8 decoding before accepting the one-time session token. Full API and web regression suite: 149 passed. See `docs/IMPLEMENTATION_STATUS_v0.55.md`; frontend production build, PostgreSQL runtime and live provider validation remain open.

## v0.54 — sign-in handoff and session hardening

Session token inputs are bounded before database lookup, OIDC identity claims are size-checked before persistence, and the browser OIDC handoff now uses a bounded URL-encoded request body with a hash-based Content Security Policy instead of `unsafe-inline`. Full API and web regression suite: 148 passed. PostgreSQL runtime, clean frontend production build, live OIDC, live provider delivery, and deployment remain unverified. See `docs/IMPLEMENTATION_STATUS_v0.54.md`.

## v0.56 — release reproducibility preflight

Run `python scripts/release_preflight.py` from the repository root before attempting a release build. It fails closed when the frontend npm lockfile is missing or inconsistent, or when required local build tools are unavailable. This preflight does not replace `npm ci`, the frontend production build, or PostgreSQL/Redis runtime testing. See `docs/IMPLEMENTATION_STATUS_v0.56.md`.

## v0.57 — strict frontend lockfile consistency

The release preflight now validates JSON structure and checks that the lockfile's root dependency declarations match `apps/web/package.json`, failing closed on malformed metadata or dependency drift. Full API + web suite: 157 passed. The real npm lockfile is still missing and Docker is unavailable in this environment, so release readiness remains blocked. See `docs/IMPLEMENTATION_STATUS_v0.57.md`.


## v0.58 — API liveness and database readiness probes

Added a lightweight `/health` liveness endpoint and a separate `/ready` readiness endpoint that executes a minimal database probe. Readiness returns a sanitized HTTP 503 when the database is unavailable, without leaking connection details. Regression coverage confirms liveness stays healthy during a database outage and readiness correctly reports success/failure. Full API + web suite: 160 passed. Docker/PostgreSQL runtime and deployment orchestration remain unverified. See `docs/IMPLEMENTATION_STATUS_v0.58.md`.


## v0.59 — webhook worker readiness

Added `/ready/worker` as a separate orchestrator probe for the durable webhook worker. It requires a recent persisted heartbeat, reports missing/stale heartbeats and failed cycles as HTTP 503, and sanitizes database errors. The heartbeat age threshold is configurable with `RANI_WORKER_HEARTBEAT_MAX_AGE_SECONDS` (default 30 seconds). Existing API liveness (`/health`) and database readiness (`/ready`) remain separate. Full API + web suite: 165 passed. Live PostgreSQL/Compose and provider tests remain outstanding. See `docs/IMPLEMENTATION_STATUS_v0.59.md`.

## v0.60 — webhook worker recovery and error-data minimization

The worker now discovers expired `processing` leases as well as pending events, preventing events from being stranded after a worker restart. Retry records persist exception type names only, not potentially sensitive exception messages. Full API + web suite: 166 passed. See `docs/IMPLEMENTATION_STATUS_v0.60.md`.

## v0.62 — atomic webhook batch claims

Webhook workers now claim an entire selected batch in one transaction before processing individual events. This prevents another worker from claiming still-pending rows whose locks were released by an earlier per-event commit. A regression test verifies the batch is fully claimed before processing starts. Full API + web suite: 168 passed. PostgreSQL multi-worker concurrency, Docker runtime, reproducible frontend build, and live provider validation remain outstanding. See `docs/IMPLEMENTATION_STATUS_v0.62.md`.

## v0.63 — PostgreSQL worker concurrency harness

Webhook batch leasing is now isolated in `claim_pending_events`, with bounded claims and one atomic status/lease commit. An opt-in two-session PostgreSQL concurrency test is available via `RANI_TEST_POSTGRES_URL`; see `docs/IMPLEMENTATION_STATUS_v0.63.md`. The test is intentionally skipped unless a dedicated migrated PostgreSQL test database is configured.


### v0.64 — webhook queue claim indexes

Adds partial indexes for pending webhook availability and stale processing leases, with Alembic migration `0014_webhook_claim_indexes`. See `docs/IMPLEMENTATION_STATUS_v0.65.md` for verification and outstanding runtime gates.


### v0.65 — Fenced webhook leases

- Added per-claim UUID lease tokens to inbound webhook events.
- Workers now finalize or schedule retries only when their ownership token still matches the stored lease.
- A reclaimed lease fences off the stale worker before processing; conditional updates also protect the finalization/retry write from a lease change during processing.
- Added regression coverage for stale-worker rejection.
- PostgreSQL two-worker execution remains opt-in via `RANI_TEST_POSTGRES_URL`.


### v0.66 — webhook lease race regression coverage

Added regression tests for a lease being reclaimed after a worker's initial ownership check, covering both stale finalization and stale retry handling. This verifies that the conditional lease-token fence protects the final database write as well as the initial processing check. No schema or runtime behavior changed. PostgreSQL multi-worker execution remains gated by `RANI_TEST_POSTGRES_URL`; see `docs/IMPLEMENTATION_STATUS_v0.66.md`.

### PostgreSQL concurrency test

The PostgreSQL-only two-worker test can be run using the isolated Compose test
database. Install `apps/api` with `.[dev,postgres]`, then run
`./scripts/run_postgres_concurrency_test.sh` from the repository root. The
runner also accepts `RANI_TEST_POSTGRES_URL` for a dedicated hosted PostgreSQL
database and skips Docker in that mode. See
`docs/POSTGRES_CONCURRENCY_TEST.md` for setup instructions.

### GitHub Actions: real PostgreSQL worker-concurrency test

The workflow `.github/workflows/rani-postgres-concurrency.yml` runs the opt-in
`tests/test_postgres_worker_concurrency.py` against a dedicated PostgreSQL test
branch. Add a repository Actions secret named `RANI_TEST_POSTGRES_URL` containing
the direct (non-pooled) connection URL for that test branch. Prefer the
`postgresql+psycopg://` SQLAlchemy URL form. The workflow installs the API's
`dev` and `postgres` extras, verifies that Psycopg's binary implementation is
active, applies Alembic migrations through the existing runner, and executes the
two-worker test. Never use the production/default branch URL for this secret.
The workflow can be started manually with `workflow_dispatch` or runs when API,
runner, or workflow files change.
