# RANI implementation status — v0.39

## Approval delivery-state tracking

This release adds explicit delivery metadata to durable outbound approvals:

- `queued` when an approval is created.
- `sending` immediately before the provider call.
- `sent` after the provider adapter returns successfully.
- `failed` for a known precondition failure before provider delivery.
- `uncertain` when the provider outcome cannot be established safely.

The API records the time of the latest delivery-state transition and extracts a provider message identifier when the provider response supplies one. Approval list/create/execute responses expose the new fields. The live Approvals UI displays delivery state and the provider message ID separately from the approval workflow status.

The existing no-blind-retry behavior is preserved: an ambiguous provider outcome is not automatically retried. A successful provider API response is recorded as `sent`; this is provider acceptance, not proof that a recipient's device displayed or read the message. Provider-specific delivery webhooks and reconciliation are future work.

## Verification

- `python -m pytest -q apps/api/tests apps/web/tests`: 93 passed.
- `python -m compileall -q apps/api/app`: passed.
- `python -m py_compile` for the new migration and approval route: passed.
- ZIP integrity checked after packaging.

## Limitations

- No live provider delivery test was performed.
- Next.js production build remains unverified because the frontend dependency tree is not installed in this environment.
- PostgreSQL migration execution and concurrent execution behavior require deployment-environment verification.
- `sent` means the provider API accepted the send request; end-recipient delivery/read receipts are not yet normalized across providers.
