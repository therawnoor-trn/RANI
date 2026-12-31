# RANI implementation status — v0.43

## Focus
Move integration health from local metadata inspection to explicit live provider credential checks.

## Implemented
- Added `POST /v1/connections/{account_id}/check`, scoped to the selected workspace and restricted to workspace owners/admins.
- Gmail checks use the stored access token (refreshing it through the existing refresh flow when needed) and verify the returned mailbox identity against the connected account.
- Telegram checks call `getMe` and verify the bot ID.
- WhatsApp Business checks the configured phone-number ID through the Graph API.
- Facebook Messenger and linked Instagram checks verify the associated Page token and Page ID through the Graph API.
- Results distinguish healthy, action-required, unknown (provider/network check unavailable), and unsupported states without returning credentials or provider exception text.
- Check outcomes are stored as non-secret health metadata and written to the workspace audit log.
- Added a same-origin Next.js proxy and an owner/admin-only Check connection control in Integration Health.
- Provider checks are explicit user-triggered operations; page refresh does not silently call external providers.

## Verification
- `python -m pytest -q apps/api/tests apps/web/tests`: 119 passed.
- Python compileall: passed.
- Python route/provider py_compile: passed.
- ZIP integrity: verified.
- Live provider requests: mocked in tests; no real external account was probed.

## Limitations
- A healthy credential check proves the provider accepted the credential for the tested read operation; it does not prove webhook delivery or outbound messaging capability.
- Meta checks verify the associated Page token; Instagram messaging-specific permissions still require an actual authorized Instagram messaging operation.
- Provider rate limits and temporary outages can produce `unknown`; users can retry manually.
- Frontend production build and Docker runtime remain unverified in this environment.
- No deployment or live provider connection is claimed.
