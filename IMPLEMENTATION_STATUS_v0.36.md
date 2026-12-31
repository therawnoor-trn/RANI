# RANI implementation status — v0.36

## Focus: Gmail threaded replies

### Implemented
- Gmail message normalization now preserves the actual RFC `Message-ID`, `In-Reply-To`, `References`, and subject headers in message metadata, alongside Gmail's provider `threadId`.
- Gmail conversation summaries expose the original subject and whether a verified RFC message ID is available for a safe reply.
- The live inbox composer uses the synced original subject and submits the selected conversation ID with the reply request.
- Gmail approval creation verifies that the conversation belongs to the selected workspace and connected Gmail account, and that the recipient matches the conversation participant.
- The API derives the Gmail provider thread ID and reply headers from the stored inbound message. These server-derived values become part of the immutable, hashed approval payload; callers cannot supply or override them.
- Approval execution sends Gmail's `threadId` together with `In-Reply-To` and `References` MIME headers.
- Threaded sends fail closed if the original RFC `Message-ID` is unavailable. Existing standalone Gmail send and draft provider methods remain compatible.
- Existing owner/admin approval and separate execution gates remain in place; requesting an approval does not send the message.

### Verification
- `python -m pytest -q apps/api/tests apps/web/tests`: **88 passed**.
- `python -m compileall -q apps/api/app`: passed.
- Explicit `py_compile` of approval, connection, provider and conversation-ingest modules: passed.
- Gmail provider request test decodes the base64url MIME payload and verifies the thread ID and reply headers.
- Gmail approval tests verify server-derived thread context, account/conversation/recipient binding, and fail-closed behavior when headers are missing.
- Next.js production build, browser E2E, Docker build and live Gmail delivery remain unverified in this environment.

### Limitations
- This implementation is verified with mocked Gmail API calls only; no live Google account authorization or real delivery has been performed.
- Replies use the latest synced inbound message's actual `Message-ID`. Users should sync the Gmail conversation before requesting a reply so the stored headers are current.
- Attachments, rich MIME formatting, and sent-message reconciliation remain future work.
