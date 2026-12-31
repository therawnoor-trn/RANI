# Implementation status — v0.3

## Implemented
- FastAPI application and health endpoint.
- API-key protected v1 routes (development bootstrap only).
- Connector capability registry for Gmail and Telegram.
- Fail-closed action risk policy and capability/risk matching.
- SQLAlchemy models for users, workspaces, memberships, connected accounts and audit events.
- Alembic initial migration.
- Workspace membership check and workspace-scoped connected-account listing.
- Connected-account responses omit credential references.
- Automated tests for policy, route protection, registry and tenant membership isolation.

## Not implemented
- Production authentication, sessions, account recovery or invitation flow.
- Workspace creation and member-management endpoints.
- Durable approval/action execution lifecycle and audit event writing.
- OAuth credentials, provider webhooks or live Gmail/Telegram calls.
- LLM planning, scoped memory retrieval or production deployment.

## Security note
The `X-Actor-ID` header is a local development identity shim only. It is not proof of identity.
Production release is blocked until real authentication, authorization hardening,
secrets-vault integration, migration deployment, and security tests are complete.

## Next engineering gate
Implement workspace creation and role-based membership administration, then connect
Telegram through its official Bot API and Gmail through OAuth.
