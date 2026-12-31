# RANI v0.45 implementation status

## Implemented
- Webhook worker now accepts a shutdown event, uses an interruptible idle wait, and does not begin another polling cycle after shutdown is requested. The process entry point handles SIGTERM and SIGINT and allows the current bounded processing cycle to finish.
- Integration health reports the age in seconds of the oldest pending webhook event and oldest dead-letter event for the selected workspace. Missing queues are represented as `null`; timestamps without timezone metadata are treated as UTC.
- Integration Health UI displays both queue-age metrics.
- Live Inbox now exposes the existing workspace-scoped unified message search API with provider filtering and clickable results that open the matching conversation.
- Gmail reply composer now supports selecting up to five PDF, PNG, JPEG, TXT or CSV attachments with a combined 5 MB limit. Attachments are encoded as base64 and submitted inside the existing approval request; approval and separate execution safeguards remain unchanged.

## Verification
- API and web test suite: 125 passed.
- Python compileall: passed.
- Targeted Python compilation for worker and connections route: passed.
- Frontend production build not run: `apps/web/node_modules` is absent, and dependency installation has previously been blocked by registry DNS/network availability.
- No live provider attachment delivery, external message send, Docker runtime, or production deployment is claimed.

## Operational notes
- Graceful shutdown is bounded by the current worker processing cycle and its configured batch size; it does not forcibly interrupt a provider operation already in progress.
- Queue age measures event age from `received_at`, not time since `available_at` or a provider-side delivery timestamp.
- Search covers messages already synchronized into RANI; it does not query Gmail, Meta, Telegram or WhatsApp remotely in real time.
- Attachment type/size checks are performed in the browser for usability and validated again by the API before the approval is stored.
