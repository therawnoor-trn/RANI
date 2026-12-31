# RANI implementation status — v0.34

## Focus: live inbox-to-approval workflow

### Implemented
- Added a same-origin server-side approval creation proxy. It rejects missing/foreign browser origins, unauthenticated sessions, missing workspace selection and workspace IDs that do not match the active server-side workspace.
- Live conversation summaries already expose the owning connected-account ID; the inbox now retains that account ID and participant ID for safe approval request construction.
- Added a live reply composer path for Telegram, WhatsApp Business, Facebook Messenger and Instagram messaging conversations.
- Reply composition creates a durable approval against the exact connected account and provider-specific payload. Meta payloads bind to the existing conversation ID; Telegram and WhatsApp payloads bind to the participant/chat identifier.
- The composer explicitly states that requesting approval does not send the message, then moves the user to the approval queue.
- Added same-origin server-side proxies for approval decisions and execution. The API bridge credentials remain server-side.
- The approval queue now supports approve, reject and a separate execute step. Execution requires a second explicit browser confirmation because it can send an external message.
- Decision and execution controls are shown only to workspace owners/admins; the backend independently enforces role and workspace membership.
- After an action, the UI refreshes approval and activity records. Provider execution remains subject to the backend's payload-integrity, expiry, provider-account and messaging-window checks.
- Added static regression tests for the new approval proxy security boundaries.

### Verification
- `python -m pytest -q apps/api/tests apps/web/tests`: **83 passed**.
- `python -m compileall -q apps/api/app`: passed.
- `python -m py_compile apps/api/app/api/routes/approvals.py apps/api/app/api/routes/connections.py`: passed.
- Static checks confirmed live reply-to-approval wiring, account-ID propagation, role-gated decision controls and separate execute action.
- ZIP integrity checked after packaging.
- Next.js production build/typecheck remains unverified because the environment does not have the Next.js/React dependency tree installed and registry access has previously failed. No Docker or browser E2E build is claimed.

### Current limitations
- Gmail compose-to-approval UX is not yet connected to the inbox composer; Gmail send remains available through the existing backend approval contract.
- This composer supports text replies only. Attachments, voice notes and rich media are not part of this release.
- The browser role gate improves UX but is not the security boundary; backend role enforcement remains authoritative.
- Meta live delivery still requires a configured Meta app, appropriate permissions/App Review, subscribed HTTPS webhooks and real account testing.
- No production deployment or live provider delivery test is claimed.

### Safety behavior
- Creating an approval never sends a message.
- Approval and execution are separate operations.
- Execution requires an owner/admin and a fresh confirmation in the UI.
- Provider-uncertain execution outcomes are not blindly retried.
