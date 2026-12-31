# RANI v0.50 — approval security and execution recovery tests

## Changes

- Added a cross-workspace approval isolation regression test. An actor from another workspace cannot list, decide, or execute an approval belonging to the first workspace; the original approval remains pending.
- Added role-boundary regression coverage proving ordinary workspace members cannot approve or execute actions reserved for owners/admins.
- Added ambiguous provider-outcome coverage. A simulated timeout marks the approval failed with `delivery_status=uncertain`; a subsequent execution attempt is rejected and the provider call is not repeated.

These are tests against the existing API routes and isolated test database. No provider code or production behaviour was changed in this release; the work hardens confidence in the existing approval safeguards.

## Verification

- API tests: 102 passed.
- Full API + web test suite: 130 passed.
- Python compileall: passed.
- ZIP integrity: passed.

## Limitations

- Provider calls are mocked; live Gmail, Telegram, WhatsApp Business, Facebook Messenger and Instagram delivery have not been verified.
- Production PostgreSQL concurrency, Docker runtime, frontend production build and deployment remain unverified.
- The ambiguous-result policy intentionally blocks automatic retries to avoid duplicate external sends. Human/provider reconciliation is still required.
