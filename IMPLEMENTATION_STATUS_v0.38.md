# RANI implementation status — v0.38

## Unified cross-provider message search

- Added `GET /v1/connections/conversations/search` for the shared message store.
- Search covers message body, sender ID, conversation participant ID/name, and serialized message metadata (including Gmail subject metadata).
- Enforces workspace membership and explicit workspace predicates on both messages and conversations.
- Supports optional provider and connected-account filters; result limits are bounded (1–100).
- Query length is bounded (2–200); SQL LIKE wildcard characters are escaped so they are literal search input.
- Results return bounded message text and conversation/provider/account metadata without credentials.
- Added authenticated same-origin Next.js proxy at `/api/rani/search`, which derives the workspace from the authenticated RANI API configuration rather than trusting a caller-supplied workspace ID.

## Verification

- `python -m pytest -q apps/api/tests apps/web/tests`: 92 passed.
- Python compilation and route syntax checks: pending final packaging pass.
- Next.js production build: not verified; frontend dependencies are not installed in this environment.
- Live provider search: not applicable; search runs against messages already synchronized into RANI.
- No live deployment is claimed.

## Known limits

- Search is database-backed, not a provider-side live search. Gmail/Telegram/WhatsApp/Meta messages must first be synchronized into the unified inbox.
- Search uses bounded SQL text matching; ranking, stemming, language-aware tokenization, and dedicated full-text indexes are future improvements.
