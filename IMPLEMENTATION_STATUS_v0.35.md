# RANI implementation status — v0.35

## Focus: Gmail inbox reply-to-approval parity

### Implemented
- Added Gmail to the live inbox reply composer provider routing.
- Gmail replies are converted into the existing `gmail_send` approval contract with the exact connected account, conversation participant email, explicit subject and message body.
- Added a required, editable email subject field for Gmail conversations. The composer refuses to request approval when the subject is blank.
- Gmail replies follow the same approval queue, owner/admin decision and separate execution flow as other providers. Composing does not send mail.
- Added regression coverage for Gmail approval routing, payload construction and required subject validation.

### Verification
- `python -m pytest -q apps/api/tests apps/web/tests`: **84 passed**.
- Python application compilation: passed.
- Approval and connection route compilation: passed.
- ZIP integrity: verified after packaging.
- Next.js production build and browser E2E remain unverified because the dependency tree is not installed in this environment.

### Limitations
- Gmail replies are currently sent as a new approved email to the conversation participant, not as a Gmail threaded reply. Gmail `threadId`/`In-Reply-To` threading is a separate follow-up.
- Subject is entered explicitly; the conversation summary does not currently store the original email subject as a distinct field.
- No live Gmail account or provider delivery test is claimed.
