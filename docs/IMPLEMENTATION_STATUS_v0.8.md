# RANI implementation status — v0.8

**Status:** Durable, payload-bound approval records and an approval-gated execution path have been added to the local engineering build. This is not a production deployment.

## Verified in this build

- Gmail, Telegram and WhatsApp Business share the normalized conversation/message schema (v0.7).
- Approval requests are workspace-scoped and bound to a connected account, provider, action, exact JSON payload hash, requesting actor and expiry.
- Only workspace owners/admins can approve or reject; only owners/admins can execute approved actions.
- Approval state transitions: pending → approved/rejected/expired; approved → executing → executed/failed.
- Execution rechecks workspace, account status, provider match, expiry and payload integrity.
- Successful repeat execution of the same approval returns the stored result without sending again.
- Provider failures/timeouts become `provider_result_unknown` and are not automatically retried, avoiding blind duplicate sends.
- Approval requests, decisions, executions and ambiguous failures create audit events.
- Existing direct-send endpoints remain available for development compatibility; production should route all outbound sends through approvals and remove the temporary confirmation-header path.

## Test and migration evidence

- `PYTHONPATH=. pytest -q`: **25 passed**.
- Python compile check: passed.
- Fresh SQLite Alembic migration chain through `0005_action_approvals`: passed.
- ZIP archive integrity: passed after packaging.
- Live provider calls and deployment: **not tested**; real provider credentials and public webhook infrastructure are not configured.

## Approval API

- `POST /v1/approvals` — create a pending approval; supported actions: `gmail_send`, `telegram_send`, `whatsapp_send`.
- `GET /v1/approvals?workspace_id=...&status=pending` — list approvals.
- `POST /v1/approvals/{id}/decision?workspace_id=...&decision=approve|reject` — owner/admin decision.
- `POST /v1/approvals/{id}/execute?workspace_id=...` — execute the exact approved payload through the matching connected provider.

All routes currently use the development `X-API-Key` and `X-Actor-ID` identity shim. Do not expose publicly.

## Remaining production gates

- Replace development identity headers with real authentication and secure sessions.
- Use PostgreSQL row-level/transactional protections and test concurrent approval execution under the production database.
- Add a durable provider idempotency/reconciliation ledger. A network timeout after provider acceptance remains inherently ambiguous; this build blocks blind retry but cannot yet reconcile provider-side delivery.
- Remove or hard-disable direct-send endpoints once approval execution is the sole outbound path.
- Add secret-manager integration, rate limits, monitoring, webhook replay protection, backup/restore and deployment automation.
- Live provider verification, Instagram professional and Facebook Pages/Messenger integrations, media support, RANI model planner, frontend UI, schedules and device companion remain outstanding.

Do not report an external send as successful unless the provider response confirms it. Do not deploy publicly with development authentication or defaults.
