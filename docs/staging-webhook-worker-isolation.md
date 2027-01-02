# Staging webhook worker isolation

This runbook describes the safe staging-only transition from the API-embedded webhook worker to a dedicated Railway worker service.

## Current architecture

The API can start the worker thread when `RANI_WEBHOOK_WORKER_ENABLED=true`. The worker also has a standalone module entrypoint:

```bash
python -m app.services.webhook_worker
```

Do not run both modes in production as an accidental side effect of scaling the API. Database leases and ownership-token fencing protect event claims, but the dedicated process still needs its own health and lifecycle verification.

## Staging rollout sequence

1. Keep the existing staging API worker enabled until the dedicated service is deployed and verified.
2. Create a separate Railway service in the existing `RANI-staging` project, using the same repository and feature branch as the API.
3. Use the same Dockerfile/build context and set the worker service start command to `python -m app.services.webhook_worker`.
4. Provide the worker only the runtime variables it needs: `DATABASE_URL`, credential-encryption configuration required by imported app settings, and any required application settings. Copy values through Railway's variable reference mechanism; never paste secrets into this document or Git.
5. Set `RANI_WEBHOOK_WORKER_ENABLED=false` on the API service only after the standalone worker has a recent healthy heartbeat and has processed a controlled staging test event.
6. Confirm the API readiness endpoint remains healthy and the worker heartbeat remains recent after the API flag change.
7. Send a duplicate Telegram test webhook and verify one durable inbound event and one normalized message.
8. Stop or roll back the standalone worker if heartbeat becomes stale, processing fails, or the API readiness check regresses. Re-enable the API-embedded worker before removing the dedicated service.

## Health and acceptance checks

- Dedicated worker heartbeat is recent.
- Latest worker cycle reports healthy.
- A controlled inbound event transitions pending -> processed.
- Exactly one normalized message exists for the provider message ID.
- Retry and dead-letter tests pass in CI.
- No provider credentials or message bodies are written to logs.
- API service no longer starts an embedded worker after cutover.

## Production gate

This runbook is for staging only. Do not create, modify, or deploy a production worker without explicit owner approval and a separate production rollout plan.
